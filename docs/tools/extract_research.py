from pathlib import Path
import re
from xml.etree import ElementTree as ET
from zipfile import ZipFile

research = Path('docs/research')
w = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
expected = sorted(research.glob('*.docx'))
assert len(expected) == 8
manifest = ['# Araştırma manifestosu', '', 'Sekiz kaynak `dd220c1e090e32c2445cb628b198a702cf7d4bcc` commit’inden okundu. Özgün DOCX dosyaları korundu. Python standart kütüphanesi ZIP ve XML ile belge gövdesi işlendi.', '', '| Özgün dosya | Çıktı | Durum | Sınırlama |', '|---|---|---|---|']

for source in expected:
    with ZipFile(source) as archive:
        assert archive.testzip() is None
        root = ET.fromstring(archive.read('word/document.xml'))
    body = root.find(w + 'body')
    assert body is not None
    assert not any(list(body.iter(w + tag)) for tag in ('tbl','drawing','altChunk','instrText'))
    output = []
    count = 0
    in_code = False
    for paragraph in body.iter(w + 'p'):
        value = ''.join({w+'br':'\n', w+'tab':'\t',w+'cr':'\n'}.get(node.tag, node.text or '') for node in paragraph.iter() if node.tag in (w+'t',w+'br',w+'tab',w+'cr'))
        style = paragraph.find(f'{w}pPr/{w}pStyle')
        numbering = paragraph.find(f'{w}pPr/{w}numPr')
        original = value
        fonts = list(paragraph.iter(w + 'rFonts'))
        is_code = bool(fonts) and all(font.get(w+'ascii') == 'Courier New' for font in fonts)
        if is_code != in_code:
            output.extend(['', '```sql' if is_code else '```', ''])
            in_code = is_code
        if value:
            count += 1
        if style is not None and (match := re.fullmatch('Heading([1-6])', style.get(w + 'val', ''))) and value:
            value = '#' * int(match[1]) + ' ' + value
        elif numbering is not None and value and not is_code:
            # Preserve list membership with Markdown bullets. The Word numbering
            # template may carry visible ordinals outside the paragraph text.
            level = numbering.find(w+'ilvl')
            value = '  ' * (int(level.get(w+'val','0')) if level is not None else 0) + '- ' + value
        if source.stem == '02_Database_Architecture':
            # The source stores the entire report in one flattened paragraph.
            # Restore only explicit section markers, retaining surrounding text.
            value = re.sub(r' (?=--- ## )', '\n\n', value)
            value = re.sub(r'--- (## \d+\.)', r'---\n\n\1', value)
            value = re.sub(r' (?=\* (?:Kaynak Bulgusu|Tasarım Önerisi):)', '\n\n', value)
            value = re.sub(r' (?=### 2[.]\d+[.] )', '\n\n', value)
            value = re.sub(r' (?=\* (?:Açıklama|Alanlar ve Veri Tipleri|Primary Key|Foreign Key|Constraint Önerileri|İlişkiler|Kullanıldığı Modüller):)', '\n', value)
            value = value.replace(' mermaid erDiagram ', '\n\n```mermaid\n%% mermaid\nerDiagram\n')
            value = re.sub(r'(") +(?=[A-Z_]+ [|o])', r'\1\n', value)
            if '\n```mermaid\n' in value:
                value = value.replace('  --- >', '\n```\n\n---\n\n>')
            plain = value.replace('```mermaid\n%% mermaid\n', 'mermaid ').replace('```', '')
        elif style is not None and re.fullmatch('Heading[1-6]', style.get(w+'val','')) and original:
            plain = value.split(' ', 1)[1]
        elif numbering is not None and original and not is_code:
            plain = value.split('- ', 1)[1]
        else:
            plain = value
        assert plain.split() == original.split(), (source, count)
        output.append(value.rstrip())
    if in_code:
        output.extend(['', '```'])

    destination = research / 'markdown' / source.with_suffix('.md').name
    destination.write_text('\n'.join(output).strip('\n')+'\n', encoding='utf-8')
    href = lambda path: path.replace(' ', '%20')
    limit = 'Tek düz paragraftaki bölüm ayraçları açıldı; özgün satır/girinti sınırları yok.' if source.name.startswith('02_') else 'Word liste numaraları madde işaretine dönüştürüldü; tipografi aktarılmadı.'
    manifest.append(f'| [{source.name}]({href(source.name)}) | [{destination.name}](markdown/{href(destination.name)}) | EXTRACTED ({count} dolu paragraf) | {limit} |')
manifest.extend(['','Sekiz belgede Word tablo, resim veya ayrı formül düğümü bulunmadı. CSV tabloları, metin olarak yazılmış formüller, atıflar ve SQL metni özgün karakterleriyle korundu. Kaynakta ayrı biçim bilgisi bulunmayan gömülü Markdown ve SQL bloklarında satır yapısı tahmin edilmedi.'])
(research / 'MANIFEST.md').write_text('\n'.join(manifest)+'\n',encoding='utf-8')
