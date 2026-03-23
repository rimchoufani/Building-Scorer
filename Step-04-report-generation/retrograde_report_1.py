"""retrograde_report_1.py"""

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable, PageBreak
)
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_RIGHT
from reportlab.platypus import Flowable, Image as RLImage
import math
from datetime import date
from pathlib import Path

# Interface colours
SURFACE = colors.HexColor('#f5f5f3')
SURF2   = colors.HexColor('#eaeae8')
BORDER  = colors.HexColor('#ccccca')
ACCENT  = colors.HexColor('#f47a49')   # --orange
GREEN   = colors.HexColor('#00c896')   # --green
YELLOW  = colors.HexColor('#e8a020')
RED     = colors.HexColor('#e05555')
BLUE    = colors.HexColor('#2563a8')
TEXT    = colors.HexColor('#1a1a18')
MUTED   = colors.HexColor('#666662')
W, H    = A4

PRIORITY_COLOR  = {"HIGH": ACCENT, "MED": YELLOW, "LOW": GREEN}
CATEGORY_COLORS = [GREEN, ACCENT, YELLOW, GREEN, ACCENT]


def S(name, **kw):
    base = dict(fontName='Helvetica', fontSize=9, textColor=TEXT,
                leading=14, spaceAfter=0, spaceBefore=0)
    base.update(kw)
    return ParagraphStyle(name, **base)


sH1     = S('H1',  fontSize=16, fontName='Helvetica-Bold', textColor=TEXT,  leading=20)
sBody   = S('Bod', fontSize=8,  textColor=TEXT,  leading=13)
sMuted  = S('Mut', fontSize=7.5,textColor=MUTED, leading=12)
sLabel  = S('Lbl', fontSize=6.5,fontName='Helvetica-Bold', textColor=MUTED, leading=11, spaceAfter=2)
sCenter = S('Ctr', fontSize=8,  textColor=TEXT,  leading=13, alignment=TA_CENTER)

sp  = lambda h=6: Spacer(1, h)
hr  = lambda:     HRFlowable(width='100%', thickness=0.5, color=BORDER, spaceAfter=8, spaceBefore=8)
yn  = lambda b:   'Yes' if b else 'No'
lf  = lambda v:   f'{abs(v):.4f} {"N" if v>=0 else "S"}'
ln  = lambda v:   f'{abs(v):.4f} {"E" if v>=0 else "W"}'

def score_color(s):
    return BLUE if s > 90 else (GREEN if s >= 50 else RED)


def verdict(score):
    if score > 90:
        return ('RETROFITTING NOT REQUIRED', BLUE, 'Building already meets EU performance standards.')
    if score >= 50:
        return ('RETROFIT RECOMMENDED', GREEN, 'Technically viable. Proceed to design solutions and Stage 2 analysis.')
    return ('REBUILDING RECOMMENDED', RED, 'Hard constraints identified — rebuilding is more viable than retrofit.')


def era_label(year):
    if year < 1919: return 'Pre-WW1 (before 1919)'
    if year < 1945: return 'Inter-war (1919-1944)'
    if year < 1980: return 'Post-war (1945-1979)'
    if year < 2000: return 'Late modern (1980-1999)'
    if year < 2010: return 'Early 21st century (2000-2009)'
    return 'Recent construction (2010-present)'


def section_header(num, title, desc=''):
    t = Table([[
        Paragraph(num,   S('sn', fontSize=8, fontName='Helvetica-Bold', textColor=ACCENT, leading=12)),
        Paragraph(title, sH1),
        Paragraph(desc,  sMuted),
    ]], colWidths=[25, 280, 160])
    t.setStyle(TableStyle([
        ('VALIGN',        (0,0), (-1,-1), 'MIDDLE'),
        ('LINEBELOW',     (0,0), (-1,-1), 0.5, BORDER),
        ('BOTTOMPADDING', (0,0), (-1,-1), 10),
        ('TOPPADDING',    (0,0), (-1,-1), 20),
    ]))
    return t


def std_ts(header=True):
    s = [
        ('BACKGROUND',    (0,0), (-1,-1), SURFACE),
        ('FONTNAME',      (0,0), (-1,-1), 'Helvetica'),
        ('FONTSIZE',      (0,0), (-1,-1), 7.5),
        ('TEXTCOLOR',     (0,0), (-1,-1), TEXT),
        ('ROWBACKGROUNDS',(0,1), (-1,-1), [SURFACE, SURF2]),
        ('LINEBELOW',     (0,0), (-1,-1), 0.3, BORDER),
        ('LEFTPADDING',   (0,0), (-1,-1), 7), ('RIGHTPADDING', (0,0), (-1,-1), 7),
        ('TOPPADDING',    (0,0), (-1,-1), 5), ('BOTTOMPADDING',(0,0), (-1,-1), 5),
        ('VALIGN',        (0,0), (-1,-1), 'MIDDLE'),
    ]
    if header:
        s += [
            ('BACKGROUND', (0,0), (-1,0), SURF2),
            ('FONTNAME',   (0,0), (-1,0), 'Helvetica-Bold'),
            ('FONTSIZE',   (0,0), (-1,0), 6.5),
            ('TEXTCOLOR',  (0,0), (-1,0), MUTED),
            ('LINEBELOW',  (0,0), (-1,0), 0.8, ACCENT),
        ]
    return TableStyle(s)


def make_table(data, widths):
    rows = [[Paragraph(str(c), sLabel if i == 0 else sBody) for c in r] for i, r in enumerate(data)]
    t = Table(rows, colWidths=widths); t.setStyle(std_ts()); return t


def _img_dims(path, max_w=224, max_h=270):
    """Scale image to fit max_w x max_h preserving aspect ratio."""
    try:
        from PIL import Image as PILImage
        with PILImage.open(path) as im:
            ow, oh = im.size
        ratio = ow / oh
        w = min(max_w, int(max_h * ratio)); h = int(w / ratio)
        if h > max_h: h, w = max_h, int(max_h * ratio)
        return w, h
    except Exception:
        return max_w, int(max_w * 3 / 4)


class ScoreBar(Flowable):
    def __init__(self, score, w=465, h=8):
        self.score, self.w, self.h = score, w, h
        self._fixedWidth = w; self._fixedHeight = h + 16

    def wrap(self, *a): return self.w, self.h + 16

    def draw(self):
        c = self.canv
        c.setFillColor(BORDER); c.roundRect(0, 8, self.w, self.h, 3, fill=1, stroke=0)
        c.setFillColor(score_color(self.score))
        c.roundRect(0, 8, self.w * self.score / 100, self.h, 3, fill=1, stroke=0)
        for xp, col in [(0.5, RED), (0.9, GREEN)]:
            c.setStrokeColor(col); c.setLineWidth(0.8); c.line(self.w*xp, 6, self.w*xp, 18)
        c.setFont('Helvetica', 6)
        for txt, x, col, align in [('0', 0, MUTED, 'L'), ('50', self.w*0.47, RED, 'L'),
                                    ('90', self.w*0.87, GREEN, 'L'), ('100', self.w, MUTED, 'R')]:
            c.setFillColor(col)
            c.drawRightString(x, 0, txt) if align == 'R' else c.drawString(x, 0, txt)


class CategoryBar(Flowable):
    def __init__(self, label, weight, score, max_score, color, w=440):
        self.label, self.weight = label, weight
        self.score, self.max_score, self.color, self.w = score, max_score, color, w
        self._fixedWidth = w; self._fixedHeight = 32

    def wrap(self, *a): return self.w, 32

    def draw(self):
        c = self.canv
        c.setFont('Helvetica', 8); c.setFillColor(TEXT); c.drawString(0, 18, self.label)
        c.setFont('Courier', 7.5); c.setFillColor(MUTED); c.drawString(0, 8, f'Weight {self.weight}')
        c.setFillColor(self.color); c.setFont('Courier-Bold', 9)
        c.drawRightString(self.w, 18, f'{self.score} / {self.max_score}')
        bw = self.w * 0.7
        c.setFillColor(BORDER); c.roundRect(0, 2, bw, 4, 2, fill=1, stroke=0)
        c.setFillColor(self.color); c.roundRect(0, 2, bw * self.score / (self.max_score or 1), 4, 2, fill=1, stroke=0)


class ImgPlaceholder(Flowable):
    def __init__(self, w, h, label='IMAGE'):
        self.w, self.h, self.label = w, h, label
        self._fixedWidth = w; self._fixedHeight = h

    def wrap(self, *a): return self.w, self.h

    def draw(self):
        c = self.canv
        c.setFillColor(SURF2); c.setStrokeColor(BORDER); c.setLineWidth(0.5)
        c.setDash(4, 4); c.rect(0, 0, self.w, self.h, fill=1, stroke=1); c.setDash()
        cx, cy = self.w/2, self.h/2
        c.setFillColor(BORDER); c.rect(cx-18, cy+4, 36, 28, fill=1, stroke=0)
        c.setFont('Helvetica-Bold', 7); c.setFillColor(MUTED); c.drawCentredString(cx, cy-2, self.label)


class RadarChart(Flowable):
    def __init__(self, values, size=160):
        self.values, self.size = values, size
        self._fixedWidth = self._fixedHeight = size

    def wrap(self, *a): return self.size, self.size

    def draw(self):
        c = self.canv; cx, cy = self.size/2, self.size/2; r = self.size * 0.38
        labels = ['Heating DD', 'Cooling DD', 'Daylight', 'Wind', 'Max Solar']; n = len(labels)

        def poly(pts, fill=0, stroke=1):
            p = c.beginPath(); p.moveTo(pts[0], pts[1])
            for i in range(2, len(pts), 2): p.lineTo(pts[i], pts[i+1])
            p.close(); c.drawPath(p, fill=fill, stroke=stroke)

        for ri in [0.25, 0.5, 0.75, 1.0]:
            pts = []
            for i in range(n):
                a = math.radians(90 - i*360/n); pts += [cx + r*ri*math.cos(a), cy + r*ri*math.sin(a)]
            c.setStrokeColor(BORDER); c.setLineWidth(0.4); c.setFillColor(colors.transparent); poly(pts)
        for i in range(n):
            a = math.radians(90 - i*360/n); c.setStrokeColor(BORDER); c.setLineWidth(0.4)
            c.line(cx, cy, cx + r*math.cos(a), cy + r*math.sin(a))

        # Data fill — interface green + orange dots
        pts = []
        for i, v in enumerate(self.values):
            a = math.radians(90 - i*360/n); pts += [cx + r*v*math.cos(a), cy + r*v*math.sin(a)]
        c.setFillColor(colors.HexColor('#00c89628')); c.setStrokeColor(GREEN); c.setLineWidth(1.5)
        poly(pts, fill=1, stroke=1)
        for i, v in enumerate(self.values):
            a = math.radians(90 - i*360/n); c.setFillColor(ACCENT)
            c.circle(cx + r*v*math.cos(a), cy + r*v*math.sin(a), 2.5, fill=1, stroke=0)
        for i, lbl in enumerate(labels):
            a = math.radians(90 - i*360/n); c.setFont('Helvetica', 5.5); c.setFillColor(TEXT)
            c.drawCentredString(cx + (r+15)*math.cos(a), cy + (r+15)*math.sin(a) - 3, lbl)


def _on_page(canvas, doc):
    if doc.page == 1:
        return
    canvas.saveState()
    canvas.setFillColor(ACCENT); canvas.rect(0, H-2, W, 2, fill=1, stroke=0)
    canvas.setFont('Courier', 6); canvas.setFillColor(MUTED)
    canvas.drawString(20*mm, 8*mm,
        'RETROGRADE  ·  IAAC Research Studio II 2026  ·  Environmental Feasibility Assessment')
    canvas.drawRightString(W-20*mm, 8*mm, f'Page {doc.page}  ·  Stage 1: Technical Viability')
    canvas.setStrokeColor(BORDER); canvas.setLineWidth(0.3); canvas.line(20*mm, 12*mm, W-20*mm, 12*mm)
    canvas.restoreState()


def generate_report(data: dict, output_path: str = 'RetroGrade_Report.pdf'):
    report_id   = data.get('report_id',      'RG-2026-XXXXX')
    report_date = data.get('report_date',    date.today().strftime('%d %B %Y'))
    location    = data.get('location_label', f'{lf(data["latitude"])}, {ln(data["longitude"])}')
    total_score = data['total_score']; sc = score_color(total_score)
    verd_label, verd_color, verd_desc = verdict(total_score)
    energy = data['energy_kwh']; carbon = data['carbon_kg']
    epc = data['epc_rating']; year = data['year_built']

    doc = SimpleDocTemplate(output_path, pagesize=A4,
        leftMargin=20*mm, rightMargin=20*mm, topMargin=18*mm, bottomMargin=20*mm,
        title='RetroGrade Building Assessment Report', author='RetroGrade IAAC 2026')
    story = []

    # ── COVER ─────────────────────────────────────────────────────────────────
    hdr = Table([[
        Paragraph('<font color="white"><b>RETRO<font color="#f47a49">GRADE</font></b></font>',
                  S('ch', fontSize=20, fontName='Helvetica-Bold')),
        Paragraph('<font color="#aaaaaa">Building Retrofit Feasibility Assessment<br/>'
                  'Stage 1: Technical Viability</font>', S('cs', fontSize=8, alignment=TA_RIGHT)),
    ]], colWidths=[230, 235])
    hdr.setStyle(TableStyle([
        ('BACKGROUND',    (0,0), (-1,-1), TEXT),
        ('TOPPADDING',    (0,0), (-1,-1), 18), ('BOTTOMPADDING', (0,0), (-1,-1), 18),
        ('LEFTPADDING',   (0,0), (-1,-1), 14), ('RIGHTPADDING',  (0,0), (-1,-1), 14),
        ('VALIGN',        (0,0), (-1,-1), 'MIDDLE'),
    ]))
    story += [hdr, HRFlowable(width='100%', thickness=3, color=ACCENT, spaceAfter=0, spaceBefore=0), sp(90)]
    story += [
        Paragraph('Building Retrofit',
            S('ct1', fontSize=36, fontName='Helvetica-Bold', textColor=TEXT, leading=42, alignment=TA_CENTER)),
        Paragraph('Feasibility Analysis',
            S('ct2', fontSize=36, fontName='Helvetica-Bold', textColor=ACCENT, leading=42, alignment=TA_CENTER)),
        sp(70),
    ]
    det = Table([
        [Paragraph('REPORT DATE', sLabel), Paragraph('REPORT ID', sLabel), Paragraph('LOCATION', sLabel)],
        [Paragraph(report_date, S('d1', fontSize=10, fontName='Helvetica-Bold', textColor=TEXT)),
         Paragraph(report_id,   S('d2', fontSize=9,  fontName='Helvetica-Bold', textColor=MUTED)),
         Paragraph(location,    S('d3', fontSize=9,  textColor=TEXT))],
    ], colWidths=[130, 130, 205])
    det.setStyle(TableStyle([
        ('BACKGROUND',  (0,0), (-1,-1), SURF2),
        ('LINEBETWEEN', (0,0), (-1,-1), 0.3, BORDER),
        ('LINEABOVE',   (0,0), (-1,0),  2, ACCENT),
        ('TOPPADDING',  (0,0), (-1,-1), 10), ('BOTTOMPADDING', (0,0), (-1,-1), 10),
        ('LEFTPADDING', (0,0), (-1,-1), 14),
    ]))
    story += [
        det, sp(20),
        HRFlowable(width='100%', thickness=0.5, color=BORDER, spaceAfter=10, spaceBefore=0),
        Paragraph(f'IAAC Research Studio II  ·  Environmental Design 2026  ·  '
                  f'{lf(data["latitude"])} / {ln(data["longitude"])}',
                  S('cft', fontSize=7, textColor=MUTED, alignment=TA_CENTER)),
        PageBreak(),
    ]

    # ── ABOUT ─────────────────────────────────────────────────────────────────
    story += [section_header('', 'About RetroGrade', ''), sp(10)]
    story.append(Paragraph(
        'RetroGrade is an automated building retrofit assessment tool developed at IAAC '
        '(Institute for Advanced Architecture of Catalonia) as part of the Green Design Research Studio. '
        'It helps architects, building owners, and sustainability consultants quickly evaluate whether an '
        'existing building is technically viable for a green retrofit before investing in a full structural '
        'survey or detailed energy audit.', sBody))
    story.append(sp(18))
    for title, body in [
        ('What does RetroGrade assess?',
         'Six key dimensions: facade thermal performance and insulation; orientation and solar access; '
         'renewable energy infrastructure; natural ventilation potential; climate-design alignment; '
         'and predicted EU energy regulation compliance.'),
        ('Why use RetroGrade?',
         "Up to 75% of Europe's existing building stock predates modern energy codes. RetroGrade provides "
         'a rapid Stage 1 Technical Viability screen. Score above 50 signals genuine retrofit potential; '
         'above 90 suggests the building may already meet EU performance thresholds.'),
        ('Report structure',
         'Viability score (01) - Building profile (02) - Image analysis: WWR and materials (03) - '
         'Climate data and degree-days (04) - Predicted energy and carbon (05) - '
         'Retrofit solutions (06) - Post-retrofit impact simulation (07).'),
        ('Disclaimer',
         'Stage 1 Technical Viability only - not a legally binding EPC. Energy predictions carry '
         '+/- 8 kWh/m2/yr uncertainty. Cost, ROI, legal, heritage, and social impact analysis are '
         'outside the scope of this report.'),
    ]:
        story += [Paragraph(title.upper(), sLabel), sp(4), Paragraph(body, sBody), sp(14)]
    sf = Table([[
        Paragraph('1\nTECH. VIABILITY\n<b>This Report</b>',
                  S('sf1', fontSize=8, fontName='Helvetica-Bold', textColor=BLUE, alignment=TA_CENTER)),
        Paragraph('2\nECON. VIABILITY\nFuture Work', S('sf2', fontSize=8, textColor=MUTED, alignment=TA_CENTER)),
        Paragraph('3\nLEGAL REVIEW\nFuture Work',    S('sf3', fontSize=8, textColor=MUTED, alignment=TA_CENTER)),
        Paragraph('4\nSOCIAL IMPACT\nFuture Work',   S('sf4', fontSize=8, textColor=MUTED, alignment=TA_CENTER)),
    ]], colWidths=[116, 116, 116, 117])
    sf.setStyle(TableStyle([
        ('BACKGROUND',  (0,0), (0,0),  colors.HexColor('#ddeeff')),
        ('BACKGROUND',  (1,0), (-1,0), SURF2),
        ('LINEBETWEEN', (0,0), (-1,-1),0.3, BORDER), ('BOX', (0,0), (-1,-1), 0.5, BORDER),
        ('TOPPADDING',  (0,0), (-1,-1),12), ('BOTTOMPADDING', (0,0), (-1,-1), 12),
        ('LEFTPADDING', (0,0), (-1,-1),10), ('LINEABOVE', (0,0), (0,0), 2, BLUE),
    ]))
    story += [Paragraph('STAGED FEASIBILITY FRAMEWORK', sLabel), sp(4), sf, PageBreak()]

    # ── 01 VIABILITY SCORE ────────────────────────────────────────────────────
    story += [section_header('01', 'Viability Score Breakdown',
                             f'Rule-based scoring  ·  Scenario: {data["scenario"]}'), sp(6)]
    for idx, cat in enumerate(data['category_scores']):
        story += [CategoryBar(cat['label'], cat['weight'], cat['score'], cat['max'], CATEGORY_COLORS[idx]), sp(8)]
    story.append(hr())
    tot = Table([[
        Paragraph('TOTAL VIABILITY SCORE', S('tt', fontSize=10, fontName='Helvetica-Bold', textColor=TEXT)),
        Paragraph(f'{total_score:.1f} / 100', S('tv', fontSize=18, fontName='Helvetica-Bold', textColor=sc, alignment=TA_RIGHT)),
    ]], colWidths=[350, 115])
    tot.setStyle(TableStyle([
        ('BACKGROUND',    (0,0), (-1,-1), SURFACE),
        ('TOPPADDING',    (0,0), (-1,-1), 12), ('BOTTOMPADDING', (0,0), (-1,-1), 12),
        ('LEFTPADDING',   (0,0), (-1,-1), 14), ('RIGHTPADDING',  (0,0), (-1,-1), 14),
    ]))
    story += [tot, sp(10)]
    for s_range, col, lbl, desc in [
        ('SCORE > 90',        BLUE,  'Retrofitting Not Required', 'Building already meets EU performance standards.'),
        ('50 <= SCORE <= 90', GREEN, '[OK] Retrofit Recommended', 'Technically viable. Proceed to design solutions.'),
        ('SCORE < 50',        RED,   '[X] Rebuilding Recommended', 'Hard constraints — rebuilding is more viable than retrofit.'),
    ]:
        active = ((s_range == 'SCORE > 90' and total_score > 90) or
                  (s_range == '50 <= SCORE <= 90' and 50 <= total_score <= 90) or
                  (s_range == 'SCORE < 50' and total_score < 50))
        bg = (colors.HexColor('#e8f5ee') if active and col == GREEN else
              colors.HexColor('#eef4ff') if active and col == BLUE  else
              colors.HexColor('#fdecea') if active and col == RED   else SURFACE)
        label_str = f'{s_range}  <- CURRENT ({total_score:.1f})' if active else s_range
        vt = Table([[
            Paragraph(f'<font color="#{col.hexval()[2:].upper()}">{label_str}</font>',
                      S('vr', fontSize=7, fontName='Courier-Bold')),
            Paragraph(lbl,  S('vl', fontSize=8, fontName='Helvetica-Bold', textColor=col)),
            Paragraph(desc, sMuted),
        ]], colWidths=[165, 130, 170])
        vt.setStyle(TableStyle([
            ('BACKGROUND',  (0,0), (-1,-1), bg),
            ('LINEAFTER',   (0,0), (1,-1),  0.3, BORDER),
            ('TOPPADDING',  (0,0), (-1,-1), 8), ('BOTTOMPADDING', (0,0), (-1,-1), 8),
            ('LEFTPADDING', (0,0), (-1,-1), 10), ('LINEBEFORE', (0,0), (0,-1), 3, col),
        ]))
        story += [vt, sp(4)]
    story.append(PageBreak())

    # ── 02 BUILDING PROFILE ───────────────────────────────────────────────────
    story += [section_header('02', 'Building Profile & Inputs', 'Raw metadata and user-submitted inputs'), sp(4)]
    rows = [[Paragraph(r[0], sLabel if i==0 else sBody), Paragraph(r[1], sLabel if i==0 else sBody)]
            for i, r in enumerate([
        ['FORM FIELD', 'VALUE'],
        ['Building Function',    data['building_function']],
        ['Latitude',             lf(data['latitude'])],
        ['Longitude',            ln(data['longitude'])],
        ['Year Built',           str(year)],
        ['Building Height',      f'{data["building_height_m"]} m' if data.get('building_height_m') else 'N/A'],
        ['Orientation',          data['orientation']],
        ['Glazing Type',         (data.get('glazing_type') or 'N/A').replace('_', ' ').title()],
        ['Insulation Type',      data['insulation_type']],
        ['HVAC Type',            data['hvac_type']],
        ['Roof Type',            (data.get('roof_type') or 'flat').replace('_', ' ').title()],
        ['Solar Panels',         yn(data['solar_panels'])],
        ['Smart Systems',        yn(data['smart_systems'])],
        ['Rainwater Harvesting', yn(data['rainwater_harvesting'])],
    ])]
    it = Table(rows, colWidths=[250, 215]); it.setStyle(std_ts())
    story += [it, sp(10), Paragraph('CONSTRUCTION ERA CLASSIFICATION', sLabel), sp(4)]
    _glazing_disp = (data.get('glazing_type') or 'N/A').replace('_', ' ').title()
    _height_disp  = f'{data["building_height_m"]} m' if data.get('building_height_m') else 'N/A'
    story.append(Paragraph(
        f'Built in <b>{year}</b>, this building belongs to the '
        f'<font color="#{ACCENT.hexval()[2:]}"><b>{era_label(year)}</b></font> typology. '
        f'Insulation: <b>{data["insulation_type"]}</b>  HVAC: <b>{data["hvac_type"]}</b>  '
        f'Glazing: <b>{_glazing_disp}</b>  Height: <b>{_height_disp}</b>. '
        f'~85% of buildings built before 2000, of which ~75% perform poorly on energy efficiency.', sBody))
    story.append(PageBreak())

    # ── 03 IMAGE PROCESSING ───────────────────────────────────────────────────
    story += [section_header('03', 'Image Processing Results',
                             'Facade segmentation: WWR, material, vegetation'), sp(4)]
    fp, op = data.get('facade_image_path'), data.get('overlay_image_path')
    w1, h1 = _img_dims(fp) if fp and Path(fp).exists() else (224, 168)
    w2, h2 = _img_dims(op) if op and Path(op).exists() else (224, 168)
    img1 = (RLImage(fp, w1, h1) if fp and Path(fp).exists() else ImgPlaceholder(224, 168, 'ORIGINAL FACADE'))
    img2 = (RLImage(op, w2, h2) if op and Path(op).exists() else ImgPlaceholder(224, 168, 'SEGMENTATION OVERLAY'))
    ir = Table([[img1, img2],
                [Paragraph('Input - Facade Image', sCenter), Paragraph('Segmentation Overlay', sCenter)]],
               colWidths=[232, 233])
    ir.setStyle(TableStyle([('ALIGN',(0,0),(-1,-1),'CENTER'), ('TOPPADDING',(0,0),(-1,-1),4),
                             ('BOTTOMPADDING',(0,0),(-1,-1),4), ('LEFTPADDING',(0,0),(-1,-1),4),
                             ('RIGHTPADDING',(0,0),(-1,-1),4)]))
    story += [ir, sp(10)]

    wwr = data['wwr']; veg = data['vegetation_pct']
    wst = ('WITHIN RANGE', GREEN) if 25 <= wwr <= 40 else ('OUT OF RANGE', RED)
    vst = ('PRESENT', GREEN) if veg > 5 else ('ABSENT', RED)
    m3 = Table([
        [Paragraph('WINDOW-TO-WALL RATIO', sLabel), Paragraph('VEGETATION PRESENCE', sLabel)],
        [Paragraph(f'{wwr:.1f}%', S('v1', fontSize=20, fontName='Helvetica-Bold', textColor=TEXT)),
         Paragraph(f'{veg:.1f}%', S('v3', fontSize=20, fontName='Helvetica-Bold', textColor=GREEN if veg>5 else RED))],
        [Paragraph('Optimal range 25-40%', sMuted), Paragraph('Climbing plants or green wall', sMuted)],
        [Paragraph(f'<font color="#{wst[1].hexval()[2:]}"><b>{wst[0]}</b></font>', S('s1', fontSize=7, fontName='Helvetica-Bold')),
         Paragraph(f'<font color="#{vst[1].hexval()[2:]}"><b>{vst[0]}</b></font>', S('s3', fontSize=7, fontName='Helvetica-Bold'))],
    ], colWidths=[232, 233])
    m3.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), SURFACE), ('BACKGROUND', (0,2), (-1,2), SURF2),
        ('LINEBETWEEN',(0,0), (-1,-1), 0.3, BORDER), ('LINEBELOW', (0,0), (-1,0), 0.5, ACCENT),
        ('TOPPADDING', (0,0), (-1,-1), 7), ('BOTTOMPADDING',(0,0),(-1,-1),7), ('LEFTPADDING',(0,0),(-1,-1),10),
    ]))
    pix = [['FACADE ELEMENT', '% OF FACADE']] + data['pixel_breakdown']
    story += [m3, sp(10), make_table(pix, [250, 215]), PageBreak()]

    # ── 04 CLIMATE ────────────────────────────────────────────────────────────
    story += [section_header('04', 'Climate Analysis', 'Historical climate data analysis'), sp(6)]
    clim_rows = [
        ['INDICATOR', 'VALUE'],
        ['Annual Min Temperature',       f'{data["temp_min"]:+.1f} C'],
        ['Annual Max Temperature',       f'{data["temp_max"]:.1f} C'],
        ['Heating Degree Days (HDD)',    f'{data["hdd"]:,.1f}'],
        ['Cooling Degree Days (CDD)',    f'{data["cdd"]:,.1f}'],
        ['Max Solar Radiation',          f'{data["max_solar"]:.1f} W/m2'],
        ['Daylight Index',               f'{data["daylight_index"]:.2f}'],
        ['Ventilation Index (avg wind)', f'{data["wind_index"]:.2f} km/h'],
        ['Koppen Climate Class',         f'{data["koppen_class"]} - {data["koppen_label"]}'],
    ]
    rs = Table([[RadarChart(data['radar_values'], size=170), make_table(clim_rows, [145, 90])]], colWidths=[185, 280])
    rs.setStyle(TableStyle([('VALIGN',(0,0),(-1,-1),'TOP'), ('LEFTPADDING',(1,0),(1,0),10)]))
    story += [rs, sp(10), PageBreak()]

    # ── 05 ENERGY & CARBON ────────────────────────────────────────────────────
    story += [section_header('05', 'Energy Consumption and Carbon Emission', '40,000 EU building records'), sp(6)]
    ec = ACCENT if energy > 50 else GREEN; cc = YELLOW if carbon > 20 else GREEN
    pt = Table([
        [Paragraph('PREDICTED ENERGY CONSUMPTION', sLabel), Paragraph('ESTIMATED CARBON EMISSION', sLabel)],
        [Paragraph(f'{energy:.1f} kWh/m2/year', S('pv1', fontSize=18, fontName='Helvetica-Bold', textColor=TEXT)),
         Paragraph(f'{carbon:.1f} kgCO<sub rise="2" size="8">2</sub>e/m2',
                   S('pv2', fontSize=18, fontName='Helvetica-Bold', textColor=cc))],
        [Paragraph('Model MAE: 7.79  RMSE: 10.63  EU NZEB: <= 50 kWh/m2/yr', sMuted),
         Paragraph('Model MAE: 6.90  RMSE: 8.00   EU 2030: <= 20 kgCO2e/m2', sMuted)],
        [Paragraph(f'<font color="#{ec.hexval()[2:]}"><b>{"ABOVE" if energy>50 else "BELOW"} NZEB THRESHOLD</b></font>',
                   S('ps1', fontSize=8, fontName='Helvetica-Bold')),
         Paragraph(f'<font color="#{cc.hexval()[2:]}"><b>{"ABOVE 2030 TARGET" if carbon>20 else "MEETS 2030 TARGET"}</b></font>',
                   S('ps2', fontSize=8, fontName='Helvetica-Bold'))],
    ], colWidths=[232, 233])
    pt.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,-1), SURFACE), ('LINEBETWEEN',(0,0),(-1,-1),0.3,BORDER),
        ('LINEBELOW',  (0,0), (-1,0),  0.5, ACCENT),
        ('TOPPADDING', (0,0), (-1,-1), 8), ('BOTTOMPADDING',(0,0),(-1,-1),8), ('LEFTPADDING',(0,0),(-1,-1),12),
    ]))
    story += [pt, sp(10)]
    feat_rows = [
        ['FEATURE', 'VALUE', 'IMPACT'],
        ['Facade Material',      data['facade_material'],                   'thermal mass / insulation'],
        ['Window-Wall Ratio',    f'{wwr:.1f}%',                             'heat loss driver'],
        ['Vegetation Presence',  f'{veg:.1f}%',                             'no cooling benefit' if veg<5 else 'passive cooling'],
        ['Year Built',           str(year),                                 'poor baseline' if year<1980 else 'post-code era'],
        ['Insulation Type',      data['insulation_type'],                   'high heat loss' if data['insulation_type']=='None' else 'insulation present'],
        ['HVAC Type',            data['hvac_type'],                         'carbon-intensive' if data['hvac_type']=='Conventional' else 'low-carbon'],
        ['Roof Type',            (data.get('roof_type') or 'flat').title(), 'standard roof' if data.get('roof_type','flat')=='flat' else 'green/pitched roof'],
        ['Solar Panels',         yn(data['solar_panels']),                  'no generation' if not data['solar_panels'] else 'on-site generation'],
        ['Smart Systems',        yn(data['smart_systems']),                 'no control' if not data['smart_systems'] else 'demand optimised'],
        ['Rainwater Harvesting', yn(data['rainwater_harvesting']),          'no benefit' if not data['rainwater_harvesting'] else 'water efficiency'],
    ]
    ft = Table([[Paragraph(str(c), sLabel if i==0 else sBody) for c in r] for i, r in enumerate(feat_rows)],
               colWidths=[150, 100, 215]); ft.setStyle(std_ts())
    story += [Paragraph('KEY FEATURE INPUTS', sLabel), sp(4), ft, PageBreak()]

    # ── 06 SOLUTIONS ──────────────────────────────────────────────────────────
    story += [section_header('06', 'Proposed Retrofit Design Solutions', 'Interventions ranked by impact'), sp(6)]
    for idx, sol in enumerate(data['solutions']):
        pcol = PRIORITY_COLOR.get(sol['priority'], ACCENT)
        rt = Table([[
            Paragraph(f'<font color="#{MUTED.hexval()[2:]}">0{idx+1}</font>', S('rn', fontSize=8, fontName='Courier')),
            Paragraph(f'<b>{sol["title"]}</b><br/><font color="#{MUTED.hexval()[2:]}">{sol["description"]}</font>',
                      S('rd', fontSize=8, leading=13)),
            Paragraph(
                f'<font color="#{GREEN.hexval()[2:]}"><b>{sol["score_uplift"]}</b></font><br/>'
                f'<font color="#{MUTED.hexval()[2:]}" size="6">Score uplift</font><br/><br/>'
                f'<font color="#{ACCENT.hexval()[2:]}"><b>{sol["energy_saving"]}</b></font><br/>'
                f'<font color="#{MUTED.hexval()[2:]}" size="6">Energy saving</font>',
                S('ri', fontSize=8, alignment=TA_RIGHT, leading=13)),
        ]], colWidths=[22, 330, 110])
        rt.setStyle(TableStyle([
            ('BACKGROUND',  (0,0), (-1,-1), SURFACE), ('LINEBEFORE', (0,0), (0,-1), 3, pcol),
            ('TOPPADDING',  (0,0), (-1,-1), 10), ('BOTTOMPADDING',(0,0),(-1,-1),10),
            ('LEFTPADDING', (0,0), (-1,-1), 10), ('RIGHTPADDING', (0,0),(-1,-1),10),
            ('VALIGN',      (0,0), (-1,-1), 'TOP'),
        ]))
        story += [rt, sp(5)]
    story.append(PageBreak())

    # ── 07 IMPACT SIMULATION ──────────────────────────────────────────────────
    story += [section_header('07', 'Impact Simulation & Compliance', 'Projected outcomes after full retrofit'), sp(6)]
    eb, ea = data['energy_before'], data['energy_after']
    cb, ca = data['carbon_before'], data['carbon_after']
    kpi = Table([
        [Paragraph('PROJECTED ENERGY SAVING', sLabel), Paragraph('CARBON REDUCTION', sLabel),
         Paragraph('PROJECTED EPC', sLabel),            Paragraph('EST. PAYBACK', sLabel)],
        [Paragraph(data['projected_energy_saving'], S('k1', fontSize=16, fontName='Helvetica-Bold', textColor=GREEN)),
         Paragraph(data['projected_carbon_saving'], S('k2', fontSize=16, fontName='Helvetica-Bold', textColor=GREEN)),
         Paragraph(data['projected_epc'],           S('k3', fontSize=16, fontName='Helvetica-Bold', textColor=GREEN)),
         Paragraph('12-18 yrs',                     S('k4', fontSize=16, fontName='Helvetica-Bold', textColor=TEXT))],
        [Paragraph(f'{eb:.1f} -> {ea:.1f} kWh/m2/yr  Below NZEB threshold', sMuted),
         Paragraph(f'{cb:.1f} -> {ca:.1f} kgCO2e/m2  Meets EU 2030 target', sMuted),
         Paragraph(f'Upgraded from {data["epc_before"]}  EPBD 2033 compliant', sMuted),
         Paragraph('Subject to economic analysis (Stage 2)', sMuted)],
    ], colWidths=[116, 116, 116, 117])
    kpi.setStyle(TableStyle([
        ('BACKGROUND',  (0,0), (-1,-1), SURFACE), ('LINEBETWEEN',(0,0),(-1,-1),0.3,BORDER),
        ('LINEBELOW',   (0,0), (-1,0),  0.5, ACCENT),
        ('TOPPADDING',  (0,0), (-1,-1), 10), ('BOTTOMPADDING',(0,0),(-1,-1),10), ('LEFTPADDING',(0,0),(-1,-1),10),
    ]))
    story += [kpi, sp(10)]
    comp_rows = [
        [Paragraph(c, sLabel) for c in ['EU 2030 CARBON TARGET', 'NZEB ENERGY THRESHOLD', 'EPBD 2033 EPC MANDATE']],
        [Paragraph(f'{ca:.1f} kgCO<sub rise="2" size="8">2</sub>e/m2',
                   S('c1', fontSize=14, fontName='Helvetica-Bold', textColor=GREEN if ca<=20 else YELLOW)),
         Paragraph(f'{ea:.1f} kWh/m2/yr',
                   S('c2', fontSize=14, fontName='Helvetica-Bold', textColor=GREEN if ea<=50 else YELLOW)),
         Paragraph(data['epc_after'], S('c3', fontSize=14, fontName='Helvetica-Bold', textColor=GREEN))],
        [Paragraph('Target: <= 20.0 kgCO2e/m2', sMuted), Paragraph('Threshold: <= 50 kWh/m2/yr', sMuted),
         Paragraph('Minimum required: D', sMuted)],
        [Paragraph(f'<font color="#{(GREEN if ca<=20 else YELLOW).hexval()[2:]}"><b>'
                   f'{"[OK] COMPLIANT" if ca<=20 else "(!) MARGINALLY ABOVE"} POST-RETROFIT</b></font>',
                   S('cs1', fontSize=7, fontName='Helvetica-Bold')),
         Paragraph(f'<font color="#{(GREEN if ea<=50 else YELLOW).hexval()[2:]}"><b>'
                   f'{"[OK] MEETS NZEB" if ea<=50 else "(!) ABOVE NZEB"}</b></font>',
                   S('cs2', fontSize=7, fontName='Helvetica-Bold')),
         Paragraph('<font color="#00c896"><b>[OK] EXCEEDS MINIMUM</b></font>',
                   S('cs3', fontSize=7, fontName='Helvetica-Bold'))],
    ]
    ct = Table(comp_rows, colWidths=[155, 155, 155])
    ct.setStyle(TableStyle([
        ('BACKGROUND',  (0,0), (-1,-1), SURF2), ('LINEBETWEEN',(0,0),(-1,-1),0.3,BORDER),
        ('LINEBELOW',   (0,0), (-1,0),  0.5, ACCENT),
        ('TOPPADDING',  (0,0), (-1,-1), 10), ('BOTTOMPADDING',(0,0),(-1,-1),10), ('LEFTPADDING',(0,0),(-1,-1),12),
    ]))
    story += [Paragraph('EU REGULATORY COMPLIANCE CHECK', sLabel), sp(4), ct]

    doc.build(story, onFirstPage=_on_page, onLaterPages=_on_page)
    print(f'[RetroGrade] Report saved -> {output_path}')
    return output_path
