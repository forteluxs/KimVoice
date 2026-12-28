"""Single melody with absolute tick positions. Ignore control and program changes."""

from io import BytesIO
from ..post.score import Note, Song


def decode(data):
    import mido

    if len(data) > 65536 or data[:4] != b"MThd":
        raise ValueError
    file = mido.MidiFile(file=BytesIO(data), charset="utf8")
    if file.type == 2 or file.ticks_per_beat <= 0:
        raise ValueError
    tempos, events, lyrics = set(), [], {}
    for track in file.tracks:
        tick = 0
        for msg in track:
            tick += msg.time
            if msg.type == "set_tempo":
                tempos.add(msg.tempo)
            if msg.type == "lyrics":
                lyrics[tick] = msg.text.strip()
            if msg.type in ("note_on", "note_off"):
                if msg.channel == 9 or len(events) >= 64:
                    raise ValueError
                events.append((tick, msg.type == "note_on" and msg.velocity > 0, msg.note, msg.channel))
    if len(tempos) > 1:
        raise ValueError
    bpm = round(mido.tempo2bpm(next(iter(tempos), 500000)))
    notes, active, end = [], None, 0

    def rest(ticks):
        beats = ticks / file.ticks_per_beat
        while beats > 0:
            if len(notes) >= 32:
                raise ValueError
            notes.append(Note(lyric="-", midi=60, beats=min(4, beats)))
            beats -= 4

    for tick, on, key, channel in sorted(events):
        if on:
            if active:
                raise ValueError
            rest(tick - end)
            active = key, channel
            start = tick
        else:
            if active != (key, channel):
                raise ValueError
            lyric = lyrics.get(start) or "la"
            if lyric == "-":
                raise ValueError
            notes.append(Note(lyric=lyric, midi=key, beats=(tick - start) / file.ticks_per_beat))
            end, active = tick, None
    if active:
        raise ValueError
    if file.type == 0 and file.tracks:
        rest(sum(m.time for m in file.tracks[0]) - end)
    return Song(notes=notes, bpm=bpm)


def encode(song):
    import mido

    out = BytesIO()
    file = mido.MidiFile(type=0, charset="utf8", ticks_per_beat=960)
    track = file.add_track()
    track.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(song.bpm)))
    delay = 0
    for note in song.notes:
        size = round(note.beats * file.ticks_per_beat)
        if note.lyric == "-":
            delay += size
            continue
        track.append(mido.MetaMessage("lyrics", text=note.lyric, time=delay))
        track.append(mido.Message("note_on", note=note.midi, velocity=90))
        track.append(mido.Message("note_off", note=note.midi, time=size))
        delay = 0
    track.append(mido.MetaMessage("end_of_track", time=delay))
    file.save(file=out)
    return out.getvalue()
