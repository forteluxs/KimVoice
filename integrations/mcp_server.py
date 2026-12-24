"""Stdio tools. The client never accepts arbitrary file paths or server URLs."""
import os
from pathlib import Path
from typing import Literal

from mcp.server.fastmcp import FastMCP
from kimvoice import KimVoice

mcp = FastMCP("KimVoice")
client = KimVoice()


@mcp.tool()
def list_voices() -> list[dict]:
    """List active voice names and IDs."""
    return client.voices()


@mcp.tool()
def generate_speech(text:str, voice:str|None=None, style:str="original",
                    language:str="id", model:str="omnivoice") -> dict:
    """Queue a local render. Poll get_job_status with the returned job_id."""
    return client.speech.submit(text,voice,style=style,language=language,model=model)


@mcp.tool()
def generate_batch(chapters:list[dict[str,str]], voice:str|None=None, style:str="original") -> dict:
    """Queue ordered chapters, each with a title and text."""
    return client.speech.batch(chapters,voice_id=voice,style=style)


@mcp.tool()
def preview_speech(text:str,voice:str|None=None) -> dict:
    """Queue a quick preview of up to 300 characters."""
    if len(text)>300:
        raise ValueError("Preview limit is 300 characters")
    return client.speech.submit(text,voice,steps=8,enhance=False)


@mcp.tool()
def get_job_status(job_id:str) -> dict:
    """Get progress and result metadata."""
    return client.status(job_id)


@mcp.tool()
def get_timeline(job_id:str) -> dict:
    """Get subtitle cues and times in milliseconds."""
    return client.timeline(job_id)


@mcp.tool()
def cancel_job(job_id:str) -> dict:
    """Cancel a render when requested by the user."""
    return client.cancel(job_id)


@mcp.tool()
def export_audio(job_id:str, format:Literal["wav","mp3","srt","json"]="wav") -> str:
    """Export to the configured local directory. Existing files are preserved."""
    audio=client.audio(job_id)
    folder=Path(os.getenv("KIMVOICE_EXPORT_DIR",Path.home()/"KimVoice-exports")).resolve()
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    return str(audio.save(folder/f"{job_id}.{format}"))


if __name__=="__main__":
    mcp.run(transport="stdio")
