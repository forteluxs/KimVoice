"""Serialize one saved edition, optionally including the selected analysis."""
from io import BytesIO
import json
import re
from textwrap import wrap

from .captions import Cue, timestamp
from .transcription import Transcript


def numbered(rows):
    for row in rows:
        yield f'{timestamp(row["start"])} – {timestamp(row["end"])}  {row["text"]}'


def sections(doc,rows):
    analysis = doc.get("analysis",{})
    if "text" in analysis:
        yield analysis["action"].title()+" · "+analysis["language"].upper(),analysis["text"].splitlines()
    for key in ("summary","chapters","highlights"):
        yield key.title(),numbered(doc[key])
    yield "Transcript",numbered(rows)


def document(parts,fmt):
    stream = BytesIO()
    if fmt=="docx":
        from docx import Document
        doc = Document()
        for title,lines in parts:
            doc.add_heading(title,level=1)
            for line in lines:
                doc.add_paragraph(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]","",line))
        doc.save(stream)
        return stream.getvalue(),"application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.lib.pagesizes import A4
    font = "DejaVuSans"
    pdfmetrics.registerFont(TTFont(font,"/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"))
    pdf = Canvas(stream,pagesize=A4)
    y = A4[1]-50
    for title,lines in parts:
        if y<110:
            pdf.showPage()
            y = A4[1]-50
        pdf.setFont(font,14)
        pdf.drawString(40,y,title)
        y -= 24
        for line in lines:
            for part in wrap(line,width=92):
                if y<45:
                    pdf.showPage()
                    y = A4[1]-50
                pdf.setFont(font,10)
                width = pdf.stringWidth(part,font,10)
                if width<=A4[0]-80:
                    pdf.drawString(40,y,part)
                else:
                    _fit(pdf,part,y,(A4[0]-80)/width)
                y -= 15
            y -= 6
    pdf.save()
    return stream.getvalue(),"application/pdf"


def _fit(pdf,text,y,scale):
    pdf.saveState()
    pdf.translate(40,y)
    pdf.scale(scale,1)
    pdf.drawString(0,0,text)
    pdf.restoreState()


def export(doc,fmt):
    if fmt=="json":
        return json.dumps(doc,ensure_ascii=False,indent=2),"application/json"
    analysis = doc.get("analysis",{})
    if fmt=="summary":
        if analysis.get("action")=="summary":
            return analysis["text"],"text/plain"
        return "\n".join(numbered(doc["summary"])),"text/plain"
    rows = []
    for i,c in enumerate(doc["cues"]):
        speaker = c.get("speaker","")
        if "labels" in analysis:
            speaker = f'S{analysis["labels"][i]}'
        text = analysis["translations"][i] if "translations" in analysis else c["text"]
        rows.append(dict(start=c["start"],end=c["end"],text=f"{speaker}: {text}" if speaker else text))
    if fmt in ("txt","srt","vtt"):
        return Transcript(cues=[Cue.model_construct(**r) for r in rows]).serialize(fmt),"text/plain"
    parts = sections(doc,rows)
    if fmt=="md":
        return "\n\n".join("## "+title+"\n\n"+"\n".join("    "+line for line in lines)
                            for title,lines in parts),"text/markdown"
    return document(parts,fmt)
