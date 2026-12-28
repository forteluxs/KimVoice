"""Only this adapter knows the OmniVoice and PEFT APIs."""
import gc
import random
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def seeded(seed):
    import torch
    state = random.getstate()
    try:
        with torch.random.fork_rng(devices=[]):
            random.seed(seed)
            torch.manual_seed(seed)
            yield
    finally:
        random.setstate(state)


def model_language(code):
    return "arb" if code=="ar" else code


class OmniEngine:
    def __init__(self, checkpoint: Path):
        self.checkpoint = checkpoint
        self.model = None
        self.adapter = None

    @property
    def loaded(self):
        return self.model is not None

    def release(self):
        self.model = self.adapter = None
        gc.collect()

    def load(self, adapter=None):
        if self.model is not None and adapter == self.adapter:
            return self.model
        self.release()
        import torch
        from omnivoice import OmniVoice
        model = OmniVoice.from_pretrained(str(self.checkpoint), device_map="cpu",
                                         dtype=torch.float32, load_asr=False)
        if adapter:
            from peft import PeftModel
            model.llm = PeftModel.from_pretrained(model.llm, str(adapter)).merge_and_unload()
        self.model, self.adapter = model.eval(), adapter
        return model

    def encode(self, audio, transcript, dest):
        model = self.load()
        prompt = model.create_voice_clone_prompt(ref_audio=str(audio), ref_text=transcript or None)
        prompt.save(str(dest))
        return prompt.ref_text

    def _asr(self):
        model = self.model if self.loaded else self.load()
        if model._asr_pipe is None:
            model.load_asr_model()
        return model

    def word_segments(self,samples,rate,language):
        return self._segments(samples,rate,language,"word")

    def lyric_segments(self,samples,rate,language):
        # Sustained vowels can trigger hundreds of identical Whisper tokens.
        options = dict(max_new_tokens=128,no_repeat_ngram_size=5)
        return self._recognize(samples,rate,language,options,return_timestamps="word")["chunks"]

    def segments(self, samples, rate, language):
        return self._segments(samples,rate,language,True)

    def _segments(self,samples,rate,language,timestamps):
        return self._recognize(samples,rate,language,return_timestamps=timestamps)["chunks"]

    def _recognize(self,samples,rate,language,limits=None,**output):
        options = {"task":"transcribe",**(limits or {})}
        if language!="auto":
            options["language"] = language
        return self._asr()._asr_pipe({"array":samples,"sampling_rate":rate},
                                     generate_kwargs=options,**output)

    def identify(self,samples,rate,language):
        result = self._recognize(samples,rate,language,return_language=True)
        if language=="auto":
            label = next((c["language"] for c in result.get("chunks",[]) if c.get("language")),"")
            language = {"indonesian":"id","english":"en","arabic":"ar"}.get(label.lower(),"auto")
        return result["text"].strip(),language

    def transcribe(self, path):
        model = self._asr()
        import soundfile as sf
        if sf.info(path).duration >= 30:
            return model._asr_pipe(str(path),return_timestamps=True)["text"].strip()
        return model.transcribe(str(path))

    def synthesize(self, request, prompt, adapter):
        from omnivoice import VoiceClonePrompt
        model = self.load(adapter)
        kw = dict(request)
        if "language" in kw:
            kw["language"] = model_language(kw["language"])
        seed = kw.pop("seed", None)
        transcript = kw.pop("prompt_text", None)
        if prompt:
            ref = VoiceClonePrompt.load(str(prompt))
            if transcript:
                ref.ref_text = transcript
            kw["voice_clone_prompt"] = ref
        if seed is None:
            return model.generate(**kw)[0], model.sampling_rate
        with seeded(seed):
            return model.generate(**kw)[0], model.sampling_rate

    def train(self, spec, samples, dest, tick):
        # Discard the mutable training model even on failure or cancellation.
        try:
            model = self.load()
            with seeded(spec.seed):
                return fit(model, spec, samples, dest, tick)
        finally:
            self.release()


def fit(model, spec, samples, dest, tick):
    import torch
    from omnivoice import VoiceClonePrompt
    from omnivoice.data.processor import OmniVoiceSampleProcessor
    from peft import LoraConfig, get_peft_model

    model.requires_grad_(False)
    model.llm = get_peft_model(model.llm, LoraConfig(
        r=spec.rank, lora_alpha=2*spec.rank, target_modules=["q_proj", "v_proj"]))
    model.llm.train()
    model.llm.config.use_cache = False
    optim = torch.optim.AdamW((p for p in model.parameters() if p.requires_grad), lr=spec.learning_rate)
    prompts = [VoiceClonePrompt.load(str(path)) for path in samples]
    for key, prompt in zip(spec.samples, prompts, strict=True):
        prompt.ref_text = spec.transcripts.get(key, prompt.ref_text)
    processor = OmniVoiceSampleProcessor(
        model.text_tokenizer, prompts[0].ref_audio_tokens.shape[0], model.config.audio_mask_id,
        prompt_ratio_range=(0, .25), mask_ratio_range=(.5, 1), drop_cond_ratio=0,
        language_ratio=1, use_pinyin_ratio=0, instruct_ratio=0, only_instruct_ratio=0)
    for i in range(spec.steps):
        tick(i, spec.steps)
        prompt = prompts[i % len(prompts)]
        batch = processor({"label": {"text": prompt.ref_text, "language_id": model_language(spec.language)},
                           "audio_tokens": prompt.ref_audio_tokens})
        length = batch.pop("length")
        optim.zero_grad(set_to_none=True)
        loss = model(**{k:v.unsqueeze(0) for k,v in batch.items()},
                     attention_mask=torch.ones(1,1,length,length,dtype=torch.bool)).loss
        if not torch.isfinite(loss):
            raise ValueError("Non-finite loss")
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1., error_if_nonfinite=True)
        optim.step()
    tick(spec.steps, spec.steps)
    model.llm.save_pretrained(str(dest), safe_serialization=True)
    return float(loss.detach())
