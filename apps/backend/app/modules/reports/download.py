from datetime import date, datetime, timezone
from io import BytesIO
from enum import Enum
from pathlib import Path
from xml.sax.saxutils import escape

from fastapi import Response
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import LongTable, Paragraph, SimpleDocTemplate, Spacer


def label(key):
    return key.replace("_"," ").title()


def xlsx(stream, records):
    book = Workbook()
    sheet = book.active
    sheet.title = "GauVikas"
    for n, row in enumerate(records, 1):
        for i, value in enumerate(row, 1):
            if isinstance(value, date) and not isinstance(value, datetime):
                value = value.isoformat()
            cell = sheet.cell(n,i,value)
            if isinstance(value,str):
                cell.data_type = "s"
            if n in (1,5):
                cell.fill = PatternFill("solid", fgColor="155E45")
                cell.font = Font(color="FFFFFF",bold=True)
            sheet.column_dimensions[get_column_letter(i)].width = 26
    for n in (1,2,3,4):
        sheet.merge_cells(start_row=n,end_row=n,start_column=1,end_column=max(2,len(records[4])))
    sheet.freeze_panes = "A6"
    sheet.auto_filter.ref = "A5:" + get_column_letter(len(records[4])) + str(len(records))
    book.save(stream)


def pdf(stream, records, generated):
    doc = SimpleDocTemplate(stream,pagesize=landscape(A4),leftMargin=24,rightMargin=24,
                            topMargin=24,bottomMargin=32,title=records[0][0])
    font = "Helvetica"
    for path in ("C:/Windows/Fonts/Nirmala.ttf","/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        if Path(path).exists():
            pdfmetrics.registerFont(TTFont("FarmText",path))
            font = "FarmText"
            break
    text = ParagraphStyle("body",fontName=font,fontSize=8,leading=11)
    heading = ParagraphStyle("head",parent=text,textColor=colors.white)
    title = ParagraphStyle("title",parent=text,fontSize=15,leading=19,textColor=colors.HexColor("#155E45"))
    def para(v, style=text):
        return Paragraph(escape("" if v is None else str(v)),style)
    story = [para(records[0][0],title),para(records[1][0]),para(records[2][0]),para(records[3][0]),Spacer(1,10)]
    table = LongTable([[para(v, heading if i == 0 else text) for v in r] for i,r in enumerate(records[4:])],
                      repeatRows=1,splitInRow=1,colWidths=[doc.width/len(records[4])]*len(records[4]))
    table.setStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#155E45")),
                    ("ROWBACKGROUNDS",(0,1),(-1,-1),[colors.white,colors.HexColor("#EDF6EF")]),
                    ("VALIGN",(0,0),(-1,-1),"TOP")])
    story.append(table)
    def footer(canvas, doc):
        canvas.setFont("Helvetica",8)
        canvas.drawString(24,14,f"GauVikas   {generated}   Page {doc.page}")
    doc.build(story,onFirstPage=footer,onLaterPages=footer)


def download(data, output, farmer):
    stream = BytesIO()
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    summary = "   ".join(f"{label(k)} {v}" for k,v in data["totals"].items())
    records = [["GauVikas / " + data["title"]], [farmer + " / " + generated], [data["scope"]],
               [summary], [label(k) for k in data["columns"]]]
    records.extend([row[k].value if isinstance(row[k], Enum) else row[k] for k in data["columns"]] for row in data["rows"])
    if output == "xlsx":
        xlsx(stream,records)
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    else:
        pdf(stream,records,generated)
        mime = "application/pdf"
    return Response(stream.getvalue(),media_type=mime,headers={
        "Content-Disposition": f'attachment; filename="GauVikas-{data["title"].replace(" ","-")}.{output}"',
        "Cache-Control":"private, no-store"})
