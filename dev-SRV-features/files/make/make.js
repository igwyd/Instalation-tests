#!/usr/bin/env node
// Generates the sources of the dev-SRV-features test files into <workdir> (see make.sh):
//   img*.png              pictures (png.js), so every document has media parts besides Editor.bin
//   docx.js xlsx.js pptx.js pdf.js form.js   DS docbuilder scripts (pictures inlined as data URLs);
//                          form.js saves form.docxf, which x2t turns into a PDF form (ONLYOFFICEFORM)
//   sample.vsdx           built here: DS cannot save Visio, so the OPC package is written by hand
// Usage: node make.js <workdir>
'use strict';
const fs = require('fs');
const path = require('path');
const zlib = require('zlib');
const { makePng, crc32 } = require('./png');

const work = path.resolve(process.argv[2] || 'work');
fs.mkdirSync(work, { recursive: true });

const imgs = [1, 2, 3, 4, 5, 6, 7, 8].map((i) => makePng(480, 300, i));
imgs.forEach((b, i) => fs.writeFileSync(path.join(work, `img${i + 1}.png`), b));
const url = (i) => 'data:image/png;base64,' + imgs[i].toString('base64');
const EMU = 36000; // per mm

const LOREM = 'This document is a test file of the dev-SRV-features workflow: the Service Worker of ONLYOFFICE Docs ' +
  'must cache every part of it (Editor.bin and each picture) and keep only the last three opened documents.';

// ---------- text document (docx; the same content is saved as pdf) ----------
const docBody = (title) => `
var oDocument = Api.GetDocument();
var p = oDocument.GetElement(0);
p.SetStyle(oDocument.GetStyle("Heading 1"));
p.AddText(${JSON.stringify(title)});
for (var i = 0; i < 3; i++) {
  var t = Api.CreateParagraph();
  t.AddText(${JSON.stringify(LOREM)});
  oDocument.Push(t);
  var ip = Api.CreateParagraph();
  ip.AddDrawing(Api.CreateImage(IMGS[i], 120 * ${EMU}, 75 * ${EMU}));
  oDocument.Push(ip);
}
var table = Api.CreateTable(4, 4);
table.SetWidth("percent", 100);
table.SetStyle(oDocument.GetStyle("Bordered"));
for (var r = 0; r < 4; r++) for (var c = 0; c < 4; c++)
  table.GetRow(r).GetCell(c).GetContent().GetElement(0).AddText(r === 0 ? "Column " + (c + 1) : "R" + r + "C" + (c + 1));
oDocument.Push(table);
`;
const imgsJs = (from, n) => `var IMGS = ${JSON.stringify(Array.from({ length: n }, (_, k) => url(from + k)))};\n`;

fs.writeFileSync(path.join(work, 'docx.js'),
  imgsJs(0, 3) + 'builder.CreateFile("docx");\n' + docBody('Service Worker test: text document') +
  'builder.SaveFile("docx", "/work/sample.docx");\nbuilder.CloseFile();\n');

fs.writeFileSync(path.join(work, 'pdf.js'),
  imgsJs(5, 3) + 'builder.CreateFile("docx");\n' + docBody('Service Worker test: PDF document') +
  'builder.SaveFile("pdf", "/work/sample.pdf");\nbuilder.CloseFile();\n');

// ---------- spreadsheet ----------
fs.writeFileSync(path.join(work, 'xlsx.js'), imgsJs(3, 2) + `
builder.CreateFile("xlsx");
var ws = Api.GetActiveSheet();
ws.SetName("Data");
ws.GetRange("A1:D1").SetValue([["Month", "Plan", "Fact", "Delta"]]);
ws.GetRange("A1:D1").SetBold(true);
var months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
for (var i = 0; i < 12; i++) {
  var r = i + 2;
  ws.GetRange("A" + r).SetValue(months[i]);
  ws.GetRange("B" + r).SetValue(100 + i * 10);
  ws.GetRange("C" + r).SetValue(95 + ((i * 37) % 40));
  ws.GetRange("D" + r).SetValue("=C" + r + "-B" + r);
}
ws.GetRange("A14").SetValue("Total");
ws.GetRange("B14").SetValue("=SUM(B2:B13)");
ws.GetRange("C14").SetValue("=SUM(C2:C13)");
ws.GetRange("D14").SetValue("=C14-B14");
ws.AddImage(IMGS[0], 90 * ${EMU}, 56 * ${EMU}, 5, 0, 1, 0);
ws.AddImage(IMGS[1], 90 * ${EMU}, 56 * ${EMU}, 5, 0, 16, 0);
builder.SaveFile("xlsx", "/work/sample.xlsx");
builder.CloseFile();
`);

// ---------- presentation ----------
fs.writeFileSync(path.join(work, 'pptx.js'), imgsJs(0, 4) + `
builder.CreateFile("pptx");
var pr = Api.GetPresentation();
for (var i = 0; i < 4; i++) {
  var slide = i === 0 ? pr.GetSlideByIndex(0) : Api.CreateSlide();
  if (i > 0) pr.AddSlide(slide);
  slide.RemoveAllObjects();
  var sh = Api.CreateShape("rect", 230 * ${EMU}, 25 * ${EMU}, Api.CreateNoFill(), Api.CreateStroke(0, Api.CreateNoFill()));
  sh.SetPosition(15 * ${EMU}, 10 * ${EMU});
  var par = sh.GetDocContent().GetElement(0);
  par.AddText("Service Worker test: slide " + (i + 1));
  slide.AddObject(sh);
  var img = Api.CreateImage(IMGS[i], 160 * ${EMU}, 100 * ${EMU});
  img.SetPosition(50 * ${EMU}, 40 * ${EMU});
  slide.AddObject(img);
}
builder.SaveFile("pptx", "/work/sample.pptx");
builder.CloseFile();
`);

// ---------- PDF form: docxf with fields, x2t makes the PDF form ----------
fs.writeFileSync(path.join(work, 'form.js'), imgsJs(7, 1) + `
builder.CreateFile("docxf");
var oDocument = Api.GetDocument();
var p = oDocument.GetElement(0);
p.SetStyle(oDocument.GetStyle("Heading 1"));
p.AddText("Service Worker test: PDF form");
var fields = [["Name", "Your name"], ["Email", "Your e-mail"], ["Company", "Company"]];
for (var i = 0; i < fields.length; i++) {
  var fp = Api.CreateParagraph();
  fp.AddText(fields[i][1] + ": ");
  fp.AddElement(Api.CreateTextForm({"key": fields[i][0], "tip": fields[i][1], "required": i === 0, "placeholder": fields[i][1]}));
  oDocument.Push(fp);
}
var cp = Api.CreateParagraph();
cp.AddElement(Api.CreateCheckBoxForm({"key": "Agree", "tip": "Agree"}));
cp.AddText(" I agree");
oDocument.Push(cp);
var ip = Api.CreateParagraph();
ip.AddDrawing(Api.CreateImage(IMGS[0], 100 * ${EMU}, 62 * ${EMU}));
oDocument.Push(ip);
builder.SaveFile("docxf", "/work/form.docxf");
builder.CloseFile();
`);

// ---------- vsdx (OPC package written by hand) ----------
const NS = 'http://schemas.microsoft.com/office/visio/2012/main';
const NSR = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships';
const REL = 'http://schemas.openxmlformats.org/package/2006/relationships';
const rels = (items) => `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Relationships xmlns="${REL}">` +
  items.map(([id, type, target]) => `<Relationship Id="${id}" Type="${type}" Target="${target}"/>`).join('') + '</Relationships>';
const cell = (n, v, u) => `<Cell N="${n}" V="${v}"${u ? ` U="${u}"` : ''}/>`;
const VIMGS = [0, 2, 4, 6];
// shapes on one page (inches, origin bottom-left): a title box, 4 pictures, rectangles joined by lines
let id = 0;
// the DS renderer needs the whole transform: without Angle/Flip a shape is not drawn
const XFORM = cell('Angle', 0) + cell('FlipX', 0) + cell('FlipY', 0) + cell('ResizeMode', 0);
// and the Geometry flags: a section without NoFill/NoLine/NoShow is not drawn
const GEO = (noFill) => cell('NoFill', noFill) + cell('NoLine', 0) + cell('NoShow', 0) + cell('NoSnap', 0) + cell('NoQuickDrag', 0);
// unit rectangle; a picture (Foreign) needs it too, otherwise the bitmap is not drawn
const RECT_GEO = `<Section N="Geometry" IX="0">${GEO(0)}<Row T="RelMoveTo" IX="1">${cell('X', 0)}${cell('Y', 0)}</Row>` +
  `<Row T="RelLineTo" IX="2">${cell('X', 1)}${cell('Y', 0)}</Row><Row T="RelLineTo" IX="3">${cell('X', 1)}${cell('Y', 1)}</Row>` +
  `<Row T="RelLineTo" IX="4">${cell('X', 0)}${cell('Y', 1)}</Row><Row T="RelLineTo" IX="5">${cell('X', 0)}${cell('Y', 0)}</Row></Section>`;
const rect = (x, y, w, h, text, fill) => `<Shape ID="${++id}" Type="Shape" LineStyle="0" FillStyle="0" TextStyle="0">` +
  cell('PinX', x) + cell('PinY', y) + cell('Width', w) + cell('Height', h) + cell('LocPinX', w / 2) + cell('LocPinY', h / 2) + XFORM +
  cell('FillForegnd', fill) + cell('LineWeight', 0.01) + cell('LineColor', '#404040') + RECT_GEO +
  `<Text>${text}</Text></Shape>`;
const line = (x1, y1, x2, y2) => `<Shape ID="${++id}" Type="Shape" LineStyle="0" FillStyle="0" TextStyle="0">` +
  cell('PinX', (x1 + x2) / 2) + cell('PinY', (y1 + y2) / 2) + cell('Width', Math.abs(x2 - x1) || 0.01) + cell('Height', Math.abs(y2 - y1) || 0.01) +
  cell('LocPinX', (Math.abs(x2 - x1) || 0.01) / 2) + cell('LocPinY', (Math.abs(y2 - y1) || 0.01) / 2) + XFORM +
  cell('BeginX', x1) + cell('BeginY', y1) + cell('EndX', x2) + cell('EndY', y2) + cell('LineWeight', 0.02) + cell('LineColor', '#2f5597') +
  `<Section N="Geometry" IX="0">${GEO(1)}<Row T="MoveTo" IX="1">${cell('X', 0)}${cell('Y', 0)}</Row>` +
  `<Row T="LineTo" IX="2">${cell('X', Math.abs(x2 - x1) || 0.01)}${cell('Y', Math.abs(y2 - y1) || 0.01)}</Row></Section></Shape>`;
const pic = (x, y, w, h, rid) => `<Shape ID="${++id}" Type="Foreign" LineStyle="0" FillStyle="0" TextStyle="0">` +
  cell('PinX', x) + cell('PinY', y) + cell('Width', w) + cell('Height', h) + cell('LocPinX', w / 2) + cell('LocPinY', h / 2) + XFORM +
  cell('ImgOffsetX', 0) + cell('ImgOffsetY', 0) + cell('ImgWidth', w) + cell('ImgHeight', h) + RECT_GEO +
  `<ForeignData ForeignType="Bitmap" CompressionType="PNG"><Rel r:id="${rid}"/></ForeignData></Shape>`;
const shapes = [
  rect(5.5, 7.9, 7, 0.6, 'Service Worker test: diagram', '#dae3f3'),
  pic(1.9, 5.8, 2.4, 1.5, 'rId1'), pic(4.4, 5.8, 2.4, 1.5, 'rId2'), pic(6.9, 5.8, 2.4, 1.5, 'rId3'), pic(9.4, 5.8, 2.4, 1.5, 'rId4'),
  rect(2, 2.5, 2, 1, 'Browser', '#e2f0d9'), rect(5.5, 2.5, 2, 1, 'Service Worker', '#fff2cc'), rect(9, 2.5, 2, 1, 'Docs', '#fbe5d6'),
  line(3, 2.5, 4.5, 2.5), line(6.5, 2.5, 8, 2.5),
].join('');
// DrawingML theme: the DS Visio reader needs it (without it the editor fails with -82 on open)
const A = 'http://schemas.openxmlformats.org/drawingml/2006/main';
const solid = (c) => `<a:solidFill><a:srgbClr val="${c}"/></a:solidFill>`;
const ln = (w) => `<a:ln w="${w}" cap="flat" cmpd="sng" algn="ctr">${solid('404040')}<a:prstDash val="solid"/><a:miter lim="800000"/></a:ln>`;
const THEME = `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<a:theme xmlns:a="${A}" name="SW test">` +
  '<a:themeElements><a:clrScheme name="SW test">' +
  '<a:dk1><a:srgbClr val="000000"/></a:dk1><a:lt1><a:srgbClr val="FFFFFF"/></a:lt1>' +
  '<a:dk2><a:srgbClr val="1F3864"/></a:dk2><a:lt2><a:srgbClr val="E7E6E6"/></a:lt2>' +
  ['2F5597', 'C55A11', '548235', 'BF9000', '7030A0', '00B0F0'].map((c, i) => `<a:accent${i + 1}><a:srgbClr val="${c}"/></a:accent${i + 1}>`).join('') +
  '<a:hlink><a:srgbClr val="0563C1"/></a:hlink><a:folHlink><a:srgbClr val="954F72"/></a:folHlink></a:clrScheme>' +
  '<a:fontScheme name="SW test"><a:majorFont><a:latin typeface="Calibri"/><a:ea typeface=""/><a:cs typeface=""/></a:majorFont>' +
  '<a:minorFont><a:latin typeface="Calibri"/><a:ea typeface=""/><a:cs typeface=""/></a:minorFont></a:fontScheme>' +
  '<a:fmtScheme name="SW test"><a:fillStyleLst>' + solid('DAE3F3') + solid('B4C7E7') + solid('8FAADC') + '</a:fillStyleLst>' +
  '<a:lnStyleLst>' + ln(9525) + ln(12700) + ln(19050) + '</a:lnStyleLst>' +
  '<a:effectStyleLst><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle><a:effectStyle><a:effectLst/></a:effectStyle></a:effectStyleLst>' +
  '<a:bgFillStyleLst>' + solid('FFFFFF') + solid('F2F2F2') + solid('D9D9D9') + '</a:bgFillStyleLst></a:fmtScheme>' +
  '</a:themeElements><a:objectDefaults/><a:extraClrSchemeLst/></a:theme>';
const vsdx = {
  '[Content_Types].xml': `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">` +
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>' +
    '<Default Extension="xml" ContentType="application/xml"/><Default Extension="png" ContentType="image/png"/>' +
    '<Override PartName="/visio/document.xml" ContentType="application/vnd.ms-visio.drawing.main+xml"/>' +
    '<Override PartName="/visio/pages/pages.xml" ContentType="application/vnd.ms-visio.pages+xml"/>' +
    '<Override PartName="/visio/pages/page1.xml" ContentType="application/vnd.ms-visio.page+xml"/>' +
    '<Override PartName="/visio/windows.xml" ContentType="application/vnd.ms-visio.windows+xml"/>' +
    '<Override PartName="/visio/theme/theme1.xml" ContentType="application/vnd.openxmlformats-officedocument.theme+xml"/>' +
    '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>' +
    '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/></Types>',
  '_rels/.rels': rels([
    ['rId1', 'http://schemas.microsoft.com/visio/2010/relationships/document', 'visio/document.xml'],
    ['rId2', 'http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties', 'docProps/core.xml'],
    ['rId3', 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties', 'docProps/app.xml'],
  ]),
  'docProps/core.xml': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" ' +
    'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>Service Worker test</dc:title><dc:creator>dev-SRV-features</dc:creator></cp:coreProperties>',
  'docProps/app.xml': '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">' +
    '<Application>dev-SRV-features make.js</Application></Properties>',
  'visio/document.xml': `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<VisioDocument xmlns="${NS}" xmlns:r="${NSR}" xml:space="preserve">` +
    '<DocumentSettings TopPage="0" DefaultTextStyle="0" DefaultLineStyle="0" DefaultFillStyle="0" DefaultGuideStyle="0"/>' +
    '<Colors/><FaceNames><FaceName NameU="Calibri" Name="Calibri"/></FaceNames>' +
    '<StyleSheets><StyleSheet ID="0" NameU="No Style" Name="No Style">' +
    // the text props are required: without the text block / Character / Paragraph defaults a shape with text fails to open
    cell('EnableLineProps', 1) + cell('EnableFillProps', 1) + cell('EnableTextProps', 1) +
    cell('LineWeight', 0.01) + cell('LineColor', '0') + cell('LinePattern', 1) + cell('FillForegnd', '1') + cell('FillBkgnd', '0') +
    cell('FillPattern', 1) + cell('LeftMargin', 0.05) + cell('RightMargin', 0.05) + cell('TopMargin', 0.05) + cell('BottomMargin', 0.05) +
    cell('VerticalAlign', 1) + cell('TextBkgnd', 0) + cell('DefaultTabStop', 0.5) + cell('TextDirection', 0) +
    '<Section N="Character"><Row IX="0">' + cell('Font', 'Calibri') + cell('Color', '0') + cell('Style', 0) + cell('Case', 0) +
    cell('Pos', 0) + cell('FontScale', 1) + cell('Size', 0.1666666666666667) + cell('Letterspace', 0) + cell('LangID', 'en-US') + '</Row></Section>' +
    '<Section N="Paragraph"><Row IX="0">' + cell('IndFirst', 0) + cell('IndLeft', 0) + cell('IndRight', 0) + cell('SpLine', -1.2) +
    cell('SpBefore', 0) + cell('SpAfter', 0) + cell('HorzAlign', 1) + cell('Bullet', 0) + cell('BulletStr', '') + cell('Flags', 0) + '</Row></Section>' +
    '<Section N="Tabs"><Row IX="0"/></Section>' +
    '</StyleSheet></StyleSheets></VisioDocument>',
  'visio/_rels/document.xml.rels': rels([
    ['rId1', 'http://schemas.microsoft.com/visio/2010/relationships/pages', 'pages/pages.xml'],
    ['rId2', 'http://schemas.microsoft.com/visio/2010/relationships/windows', 'windows.xml'],
    ['rId3', 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/theme', 'theme/theme1.xml'],
  ]),
  'visio/theme/theme1.xml': THEME,
  'visio/windows.xml': `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Windows xmlns="${NS}" xmlns:r="${NSR}" xml:space="preserve">` +
    '<Window ID="0" WindowType="Drawing" WindowState="1073741824" ViewScale="-1" ViewCenterX="5.5" ViewCenterY="4.25" Page="0"/></Windows>',
  'visio/pages/pages.xml': `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<Pages xmlns="${NS}" xmlns:r="${NSR}" xml:space="preserve">` +
    '<Page ID="0" NameU="Page-1" Name="Page-1"><PageSheet LineStyle="0" FillStyle="0" TextStyle="0">' +
    cell('PageWidth', 11) + cell('PageHeight', 8.5) + cell('PageScale', 1, 'IN') + cell('DrawingScale', 1, 'IN_F') +
    cell('DrawingSizeType', 0) + cell('DrawingScaleType', 0) +
    '</PageSheet><Rel r:id="rId1"/></Page></Pages>',
  'visio/pages/_rels/pages.xml.rels': rels([['rId1', 'http://schemas.microsoft.com/visio/2010/relationships/page', 'page1.xml']]),
  'visio/pages/page1.xml': `<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<PageContents xmlns="${NS}" xmlns:r="${NSR}" xml:space="preserve">` +
    `<Shapes>${shapes}</Shapes></PageContents>`,
  'visio/pages/_rels/page1.xml.rels': rels(VIMGS.map((k, i) =>
    [`rId${i + 1}`, 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/image', `../media/image${i + 1}.png`])),
};
VIMGS.forEach((k, i) => { vsdx[`visio/media/image${i + 1}.png`] = imgs[k]; });
fs.writeFileSync(path.join(work, 'sample.vsdx'), zip(vsdx));

// minimal ZIP writer (deflate), fixed timestamp so the output does not change between runs
function zip(files) {
  const local = [], central = [];
  let offset = 0;
  const DOS_TIME = 0, DOS_DATE = ((2026 - 1980) << 9) | (1 << 5) | 1;
  for (const [name, content] of Object.entries(files)) {
    const data = Buffer.isBuffer(content) ? content : Buffer.from(content, 'utf8');
    const comp = zlib.deflateRawSync(data, { level: 9 });
    const nameBuf = Buffer.from(name, 'utf8');
    const crc = crc32(data);
    const h = Buffer.alloc(30);
    h.writeUInt32LE(0x04034b50, 0); h.writeUInt16LE(20, 4); h.writeUInt16LE(0x0800, 6); h.writeUInt16LE(8, 8);
    h.writeUInt16LE(DOS_TIME, 10); h.writeUInt16LE(DOS_DATE, 12); h.writeUInt32LE(crc, 14);
    h.writeUInt32LE(comp.length, 18); h.writeUInt32LE(data.length, 22); h.writeUInt16LE(nameBuf.length, 26); h.writeUInt16LE(0, 28);
    local.push(h, nameBuf, comp);
    const c = Buffer.alloc(46);
    c.writeUInt32LE(0x02014b50, 0); c.writeUInt16LE(20, 4); c.writeUInt16LE(20, 6); c.writeUInt16LE(0x0800, 8); c.writeUInt16LE(8, 10);
    c.writeUInt16LE(DOS_TIME, 12); c.writeUInt16LE(DOS_DATE, 14); c.writeUInt32LE(crc, 16); c.writeUInt32LE(comp.length, 20);
    c.writeUInt32LE(data.length, 24); c.writeUInt16LE(nameBuf.length, 28); c.writeUInt32LE(offset, 42);
    central.push(c, nameBuf);
    offset += 30 + nameBuf.length + comp.length;
  }
  const cd = Buffer.concat(central);
  const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0); end.writeUInt16LE(Object.keys(files).length, 8); end.writeUInt16LE(Object.keys(files).length, 10);
  end.writeUInt32LE(cd.length, 12); end.writeUInt32LE(offset, 16);
  return Buffer.concat([...local, cd, end]);
}
console.log('generated in', work, ':', fs.readdirSync(work).join(' '));
