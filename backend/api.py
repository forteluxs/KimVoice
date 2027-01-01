"""Local KimVoice HTTP endpoints."""
import asyncio
import os
from contextlib import asynccontextmanager
from functools import partial
import json
from typing import Literal

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse

from .http_limits import uploaded_bytes
from . import audio, studio_routes, tool_routes
from .config import ROOT, directory
from .openvoice_adapter import OpenVoice
from .voiceswap import VoiceSwap
from .separation import VocalSeparator
from .workshop import Workshop
from . import tiny, verses, transcript_routes, transcript_sources, review_routes
from .transcript_review import Review
from .local_writer import LocalWriter
from .diarization import WeSpeaker, cluster
from .cloning import routes as cloning_routes
from .cloning.studio import CloneStudio
from .evaluation import routes as evaluation_routes
from .evaluation.runner import Evaluator
from .evaluation.performance import Benchmark
from .evaluation.acoustic import dnsmos, delivery, session
from .audio_chat import AudioChat
from .sound_context import classifier, sound_events
from .evaluation import phonemes
from .transcription import Transcriber
from .developer import Developer
from .public import public_routes
from .domain import Scene, Alternatives, Comparison, Dataset, Key, ProfileEdit, Project, Remix, Render, Selection, Training, Voice, uid
from .speech import defaults
from .pronunciation import SpeechLanguage
from .jobs import Queue
from .service import Production
from .music.flash import Flash
from .music.service import MusicStudio
from .music import routes as music_routes
from .post.studio import Studio
from .pitch import routes as pitch_routes, service as pitch_service
from .pitch.synkopa import Synkopa
from .pitch import production as vocal_post, enhance
from .vocals import routes as vocal_routes, world
from .vocals.studio import VocalStudio
from .post import routes as post_routes
from .store import Conflict, SQLite


def install(app, root, engine, version, providers=None):
    root.mkdir(parents=True,exist_ok=True,mode=0o700)
    db = SQLite(root/"kimvoice.sqlite3")
    production = Production(root,db,engine,version,providers)
    studio = Studio(root,db,production.clip)
    pitch = Synkopa(os.environ.get("KIMVOICE_SYNKOPA_CLI"))
    vocals = VocalStudio(studio,world,lambda *args: engine.lyric_segments(*args))
    dev = Developer(db)
    app.middleware("http")(dev.monitor)
    weights = directory("KIMVOICE_MODELS","models")/"hdemucs_high_trained.pt"
    noise_model = weights.parent/"bd.rnnn"
    separator = VocalSeparator(weights)
    provider = OpenVoice(ROOT/"vendor/OpenVoice",directory("KIMVOICE_MODELS","models")/"openvoice-v2")
    workshop = Workshop(root,db,engine,separator,production.clip,VoiceSwap(provider,separator))

    kajian_home = directory('KIMVOICE_MODELS','models')/'kajian'

    def kajian(mode):
        langs = {'mixed':['id','ar','en'],'murottal':['ar'],'tiny-id':['id']}[mode]
        return tiny.Tiny(kajian_home,langs),verses.corpus(kajian_home)

    transcriber = Transcriber(root,engine,transcript_sources.youtube,kajian)

    folder = directory("KIMVOICE_MODELS","models")/"transcripts"
    evaluation_models = folder.parent/"evaluation"
    speaker = WeSpeaker(folder/"voxceleb_resnet34.onnx")
    mos = partial(dnsmos,evaluation_models/"dnsmos.onnx")
    emotion = partial(delivery,evaluation_models/"e2v_base.int8-web.onnx")
    clones = CloneStudio(root,db,engine,speaker.signature,cluster,mos,emotion,separator.separate)
    evaluator = Evaluator(root,engine,mos,
                          speaker.signature,Benchmark(root,production.provider),
                          partial(phonemes.evaluate,evaluation_models),
                          emotion)
    writer = LocalWriter(folder/"Qwen3-1.7B-Q8_0.gguf")

    def speak(text,language):
        scene = Scene(text=text[:2000])
        project = Project(title="Audio chat",scenes=[scene],language=language)
        return production.clip(project,scene).stem

    chat = AudioChat(root,engine,writer,partial(sound_events,evaluation_models),speak)
    review = Review(db,root,speaker,writer,chat)

    def clear_evaluation_models():
        session.cache_clear()
        phonemes.load.cache_clear()

    def release_for_music():
        clear_evaluation_models()
        engine.release()

    flash = Flash(directory("KIMVOICE_FLASH_RUNTIME",".runtime/flash"),
                  directory("KIMVOICE_FLASH_MODEL",weights.parent/"ace-flash/flash.gguf"))
    music = MusicStudio(studio,flash,workshop.swap,release_for_music)

    # One serialized worker. Publish snapshots without writing telemetry to SQLite.
    live_music = {}

    def execute(kind,key,payload,tick):
        if kind=="pitch_enhance":
            return enhance.process(studio, noise_model, payload, tick)
        if kind=="pitch_split":
            release_for_music()
            return vocal_post.split(studio, separator, payload, tick)
        if kind=="pitch_master":
            return vocal_post.master(studio, key, payload, tick)
        if kind=="pitch":
            return pitch_service.process(studio,pitch,payload,tick)
        if kind=="music":
            def observe(data):
                if data is None:
                    live_music.pop(key, None)
                else:
                    live_music[key] = data
            return music.generate(payload,tick,observe)
        if kind=="music_swap":
            return music.convert(payload,tick)
        if kind=="vocal":
            return vocals.render(payload,tick)
        if kind=="vocal_review":
            return vocals.review(payload["asset"],tick,payload.get("text"))
        if kind=="sing":
            return studio.vocal(payload,tick)
        if kind=="post_assist":
            detect = classifier(evaluation_models)
            return studio.export(key,payload,tick,assisted=True,detect=detect)
        if kind=="post_mix":
            return studio.export(key,payload,tick)
        if kind=="release":
            clear_evaluation_models()
        if kind=="clone_scan":
            return clones.scan(payload,tick)
        if kind=="clone_build":
            return clones.build(key,payload,tick)
        if kind=="evaluation":
            return evaluator.run(payload,tick)
        if kind=="analysis":
            return review.run(payload,tick)
        if kind=="transcript":
            return transcriber.run(payload,tick)
        if kind=="tool":
            return workshop.execute(key,payload,tick)
        return production.execute(kind,key,payload,tick)

    queue = Queue(db,execute)

    closing = asyncio.Event()

    def begin_shutdown():
        closing.set()
        queue.request_stop()

    app.state.begin_shutdown = begin_shutdown

    @asynccontextmanager
    async def lifespan(_):
        loop = asyncio.get_running_loop()
        queue.on_terminal = lambda event: loop.call_soon_threadsafe(dev.events.put_nowait,event)
        dispatcher = asyncio.create_task(dev.deliver())
        queue.start()
        try:
            yield
        finally:
            begin_shutdown()
            await asyncio.to_thread(queue.close)
            clear_evaluation_models()
            engine.release()
            try:
                await asyncio.wait_for(dev.events.join(), timeout=3)
            except asyncio.TimeoutError:
                pass
            dispatcher.cancel()
            await asyncio.gather(dispatcher, return_exceptions=True)

    api = APIRouter(prefix="/voice/api",lifespan=lifespan)

    @app.exception_handler(Conflict)
    async def conflict(_, e):
        return JSONResponse({"detail":str(e)},409)

    def get(kind, key):
        try:
            return db.get(kind,key)
        except KeyError:
            raise HTTPException(404,"Not found")

    @api.get("/library")
    def library():
        return dict(voices=db.items("voice"), adapters=db.items("adapter"),
                    projects=[dict(id=x["id"],title=x["title"],revision=x["revision"])
                              for x in db.items("project")],
                    providers=["omnivoice",*production.providers],model=version,loaded=engine.loaded,rate=audio.RATE)

    @api.put("/voices/{key}")
    def edit_voice(key: Key, revision: int, edit: ProfileEdit):
        profile = get("voice",key)
        for field in ("revision","id"):
            del profile[field]
        db.put("voice",key,profile | edit.model_dump(),revision)
        return get("voice",key)

    @api.get("/dictionary")
    def dictionary(language: SpeechLanguage="id", natural: bool=False):
        return defaults(language,natural)

    @api.post("/preview")
    def preview(spec: Selection):
        return production.preview(spec.project,spec.only)

    @api.post("/takes")
    def takes(spec: Alternatives):
        if spec.project.provider == "laras":
            raise HTTPException(422,"Take comparison requires OmniVoice or VoxCPM2")
        scene = spec.project.scenes[spec.only]
        if scene.voice:
            get("voice",scene.voice)
        title = f"{spec.project.title} · {spec.only+1} × {spec.count}"
        return queue.submit("takes",title,spec.model_dump())

    @api.get("/projects/{key}")
    def read(key: Key):
        return get("project",key)

    @api.post("/projects")
    def create(project: Project):
        key = uid()
        return dict(id=key,revision=db.put("project",key,project.model_dump()))

    @api.put("/projects/{key}")
    def update(key: Key, revision: int, project: Project):
        return dict(id=key,revision=db.put("project",key,project.model_dump(),revision))

    @api.post("/render")
    def render(spec: Render):
        try:
            production.provider(spec.project)
        except ValueError as error:
            raise HTTPException(422,str(error)) from error
        for voice in {s.voice for s in spec.project.scenes if s.voice}:
            get("voice",voice)
        title = spec.project.title
        if spec.only is not None:
            title += f" · {spec.only+1}"
        return queue.submit("render",title,spec.model_dump())

    @api.post("/jobs/{key}/mix")
    def remix(key: Key, changes: Remix):
        job = get("job", key)
        if "master_source" in job["payload"]:
            raise HTTPException(409,"Edit the source VO first")
        try:
            spec = changes.prepare(job)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        title = spec.project.title + " · Mix"
        if spec.only is not None:
            title += f" · {spec.only+1}"
        return queue.submit("render", title, dict(**spec.model_dump(), mix_source=key))

    @api.post("/reference")
    def reference(name: str=Form(min_length=1,max_length=150),
                  transcript: str=Form("",max_length=1500), start: float=Form(0,ge=0,le=3600),
                  duration: float=Form(10,ge=1,le=20), file: UploadFile=File()):
        if not name.strip():
            raise HTTPException(422,"Name required")
        voice = Voice(name=name,transcript=transcript.strip())
        key = uid()
        data = uploaded_bytes(file)
        try:
            audio.reference(data,start,duration,root/f"{key}.wav")
        except ValueError as e:
            raise HTTPException(422,str(e)) from e
        return queue.submit("voice",voice.name,voice.model_dump(),key)

    @api.post("/design")
    def design(spec: Voice):
        if not (spec.design or spec.adapter):
            raise HTTPException(422,"Select a design or adapter")
        if spec.adapter:
            get("adapter",spec.adapter)
        if spec.reference:
            get("voice",spec.reference)
        return queue.submit("voice",spec.name,spec.model_dump())

    @api.post("/training/check")
    def inspect(spec: Dataset):
        try:
            return production.training.inspect(spec)
        except KeyError as error:
            raise HTTPException(404,"Unknown sample") from error
        except ValueError as error:
            raise HTTPException(422,str(error)) from error

    @api.post("/training/compare")
    def compare(spec: Comparison):
        adapter = get("adapter",spec.adapter)
        get("voice",spec.reference)
        return queue.submit("comparison",adapter["name"]+" · A/B",spec.model_dump())

    @api.post("/training")
    def train(spec: Training):
        inspect(spec)
        return queue.submit("training",spec.name,spec.model_dump())

    @api.post("/load")
    def load():
        return queue.submit("load","OmniVoice",{})

    @api.post("/release")
    def release():
        return queue.submit("release","OmniVoice",{})

    @api.get("/files/{key}.{ext}")
    def media(key: Key, ext: Literal["wav","mp3","srt"]):
        path = root/f"{key}.{ext}"
        if not path.is_file():
            raise HTTPException(404)
        return FileResponse(path)

    @api.get("/jobs/{key}")
    def snapshot(key: Key):
        return get("job",key)

    @api.post("/cancel/{key}")
    def cancel(key: Key):
        get("job",key)
        queue.cancel(key)

    @api.post("/retry/{key}")
    def retry(key: Key):
        job = get("job",key)
        if job["state"] not in ("failed","cancelled"):
            raise HTTPException(409)
        new = uid()
        if job["kind"]=="voice" and not (job["payload"]["design"] or job["payload"]["adapter"]):
            import shutil
            shutil.copyfile(root/f"{key}.wav",root/f"{new}.wav")
        return queue.submit(job["kind"],job["title"],job["payload"],new)

    @api.get("/events")
    async def events():
        async def stream():
            seen = -1
            while not closing.is_set():
                current = queue.version
                if current != seen:
                    rows = await asyncio.to_thread(db.job_summaries)
                    yield "data: "+json.dumps(rows)+"\n\n"
                    seen = current
                try:
                    await asyncio.wait_for(closing.wait(), timeout=.65)
                except asyncio.TimeoutError:
                    pass
        return StreamingResponse(stream(),media_type="text/event-stream",headers={"Cache-Control":"no-cache"})

    @api.get("/post/music/live/{key}")
    def music_status(key: Key):
        return live_music.get(key)

    api.include_router(music_routes.routes(music,queue,get,provider.available,weights))
    api.include_router(vocal_routes.routes(queue,get))
    api.include_router(pitch_routes.routes(pitch,queue,provider.available,weights.is_file,noise_model.is_file))
    api.include_router(post_routes.routes(studio,queue,get))
    api.include_router(cloning_routes.routes(root,queue,get))
    api.include_router(evaluation_routes.routes(queue,get))
    api.include_router(review_routes.routes(review,queue,get))
    api.include_router(transcript_routes.routes(root,queue,get,kajian_home))
    api.include_router(tool_routes.routes(root,db,get,queue,weights,provider.available))
    api.include_router(studio_routes.routes(root,db,get,queue))
    app.include_router(api)
    app.include_router(dev.router())
    app.include_router(public_routes(dev,db,queue,production,reference,media))
