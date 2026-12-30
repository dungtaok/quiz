#!/usr/bin/env python3
"""Syncs all study materials from on_tap/*.md and cauhoi/*.txt into web/data.js."""
import os
import re
import json

WEB_DIR = os.path.dirname(os.path.abspath(__file__))
ON_TAP_DIR = os.path.dirname(WEB_DIR)
ANM_DIR = os.path.dirname(ON_TAP_DIR)
CAUHOI_DIR = os.path.join(ANM_DIR, 'cauhoi')


def parse_cauhoi_folder(folder):
    if not os.path.isdir(folder):
        return [], []
    questions = []
    sets_meta = []
    qid = 1

    for fname in sorted(os.listdir(folder)):
        if not fname.endswith('.txt'):
            continue
        path = os.path.join(folder, fname)
        text = open(path, encoding='utf-8').read()

        # Detect chapter & title from filename / header
        m_num = re.search(r'Bai0*(\d+)', fname, re.I)
        ch_num = int(m_num.group(1)) if m_num else 0
        chapter_label = f'Bài {ch_num}' if ch_num else fname.replace('.txt', '')

        title_line = ''
        for line in text.splitlines()[:10]:
            if 'BÀI' in line.upper() and ('-' in line or ':' in line):
                title_line = line.strip()
                break
        m_title = re.search(r'BÀI\s*\d+\)?\s*[:–-]\s*(.+)', title_line, re.I)
        chapter_title = m_title.group(1).strip() if m_title else chapter_label

        # Split question part and answer part
        ans_split = re.search(r'(?:^|\n)={10,}\n(?:PHẦN\s*2\s*:\s*)?BẢNG ĐÁP ÁN[^\n]*\n={10,}', text, re.I)
        if not ans_split:
            ans_split = re.search(r'(?:^|\n)(?:PHẦN\s*2\s*:\s*)?BẢNG ĐÁP ÁN[^\n]*', text, re.I)

        q_text = text[:ans_split.start()] if ans_split else text
        a_text = text[ans_split.end():] if ans_split else ''

        # Parse answers (handles all 3 formats)
        ans_map = {}
        # Format 1: Câu 1 [Dễ]: Đáp án B — ...
        for m in re.finditer(r'^Câu\s+0*(\d+)\s*\[[^\]]*\]\s*:\s*Đáp án\s+([A-D])\s*[—–-]\s*(.+)$', a_text, re.M):
            ans_map[int(m.group(1))] = (m.group(2).strip(), m.group(3).strip())
        # Format 2: Câu 001: B | Giải thích: ...
        for m in re.finditer(r'^Câu\s+0*(\d+)\s*:\s*([A-D])\s*\|\s*Giải thích\s*:\s*(.+)$', a_text, re.M):
            ans_map[int(m.group(1))] = (m.group(2).strip(), m.group(3).strip())
        # Format 3: Câu 1: B\n  -> Giải thích: ...
        for m in re.finditer(r'^Câu\s+0*(\d+)\s*:\s*([A-D])\s*\n\s*->\s*Giải thích\s*:\s*(.+)$', a_text, re.M):
            ans_map[int(m.group(1))] = (m.group(2).strip(), m.group(3).strip())

        # Parse questions
        file_count = 0
        blocks = re.split(r'\n(?=Câu\s+\d+\s*\[)', q_text)
        for blk in blocks:
            mq = re.match(r'^Câu\s+0*(\d+)\s*\[([^\]]+)\]\s*:\s*(.*)', blk.strip(), re.S)
            if not mq:
                continue
            num = int(mq.group(1))
            tag = mq.group(2).strip()
            rest = mq.group(3).strip()

            tag_lower = tag.lower()
            if 'khó' in tag_lower:
                diff = 'hard'
            elif 'trung bình' in tag_lower:
                diff = 'medium'
            else:
                diff = 'easy'

            # Topic tag after '-' if present
            topic = ''
            if '-' in tag:
                topic = tag.split('-', 1)[1].strip()

            opt_matches = list(re.finditer(r'^\s*([A-D])\.\s+(.*)$', rest, re.M))
            if len(opt_matches) < 4:
                continue
            stem = rest[:opt_matches[0].start()].strip()
            options = {}
            for idx_m, om in enumerate(opt_matches[:4]):
                end_pos = opt_matches[idx_m + 1].start() if idx_m + 1 < len(opt_matches) else len(rest)
                opt_val = rest[om.start(2):end_pos].strip()
                opt_val = re.sub(r'\n\s*[-=]{10,}[\s\S]*$', '', opt_val).strip()
                options[om.group(1)] = opt_val

            ans, exp = ans_map.get(num, ('', ''))
            if len(options) == 4 and ans in 'ABCD':
                questions.append({
                    'id': f'ch_{qid}',
                    'source': 'cauhoi',
                    'sourceFile': fname,
                    'chapter': chapter_label,
                    'chapterNum': ch_num,
                    'chapterTitle': chapter_title,
                    'topic': topic,
                    'difficulty': diff,
                    'question': stem,
                    'options': options,
                    'answer': ans,
                    'explanation': exp
                })
                qid += 1
                file_count += 1

        sets_meta.append({
            'file': fname,
            'chapter': chapter_label,
            'chapterNum': ch_num,
            'title': chapter_title,
            'count': file_count
        })

    return questions, sets_meta


def parse_quiz_md(path):
    if not os.path.isfile(path):
        return []
    text = open(path, encoding='utf-8').read()
    sections = re.split(r'\n(?=## )', text)
    questions = []
    qid = 1
    for sec in sections:
        m_head = re.match(r'## ([^\n]+)', sec)
        if not m_head:
            continue
        heading = m_head.group(1).strip()
        if 'QUIZ' not in heading.upper():
            continue
        m_ch = re.search(r'BÀI\s+([0-9]+(?:\s*&\s*[0-9]+)?)', heading, re.I)
        ch_num_str = m_ch.group(1).replace(' ', '') if m_ch else 'Khác'
        m_first_num = re.search(r'\d+', ch_num_str)
        ch_num = int(m_first_num.group(0)) if m_first_num else 99
        ch_title = re.sub(r'^(BỔ SUNG\s+)?QUIZ\s+', '', heading, flags=re.I).strip()

        ans_map = {}
        m_det = re.search(r'<details>.*?</details>', sec, flags=re.S)
        if m_det:
            for line in m_det.group(0).splitlines():
                ma = re.match(r'\s*(\d+)\.\s+\*\*([A-D])\*\*\s*[–-]\s*(.*)', line)
                if ma:
                    ans_map[int(ma.group(1))] = (ma.group(2), ma.group(3).strip())

        body = sec[:m_det.start()] if m_det else sec
        for qb in re.split(r'\n(?=\*\*Câu\s+\d+)', body):
            mq = re.match(r'\*\*Câu\s+(\d+)\s*([🟢🟡🔴])?\.\*\*\s*(.*)', qb, flags=re.S)
            if not mq:
                continue
            num = int(mq.group(1))
            diff_icon = mq.group(2)
            diff = 'hard' if diff_icon == '🔴' else ('medium' if diff_icon == '🟡' else 'easy')
            rest = mq.group(3).strip()
            opt_lines = re.findall(r'^\*\s+([A-D])\.\s+(.*)$', rest, flags=re.M)
            first_opt = re.search(r'^\*\s+A\.\s+', rest, flags=re.M)
            stem = rest[:first_opt.start()].strip() if first_opt else rest
            options = {k: v.strip() for k, v in opt_lines}
            ans, exp = ans_map.get(num, ('', ''))
            if len(options) == 4 and ans in 'ABCD':
                questions.append({
                    'id': f'ot_{qid}',
                    'source': 'on_tap',
                    'chapter': f'Bài {ch_num_str}',
                    'chapterNum': ch_num,
                    'chapterTitle': ch_title,
                    'topic': '',
                    'difficulty': diff,
                    'question': stem,
                    'options': options,
                    'answer': ans,
                    'explanation': exp
                })
                qid += 1
    return questions


def parse_essay_md(path):
    if not os.path.isfile(path):
        return []
    text = open(path, encoding='utf-8').read()
    sections = re.split(r'\n(?=## )', text)
    essays = []
    eid = 1
    for sec in sections:
        m_head = re.match(r'## ([^\n]+)', sec)
        if not m_head:
            continue
        heading = m_head.group(1).strip()
        if 'TỰ LUẬN' not in heading.upper():
            continue
        m_ch = re.search(r'BÀI\s+([0-9]+(?:[\s,&]+(?:BÀI\s+)?[0-9]+)*)', heading, re.I)
        ch_label = ('Bài ' + re.sub(r'BÀI\s+', '', m_ch.group(1), flags=re.I).strip()) if m_ch else heading
        ch_title = re.sub(r'^(BỔ SUNG\s+)?TỰ LUẬN\s+', '', heading, flags=re.I).strip()

        m_det = re.search(r'<details>.*?</details>', sec, flags=re.S)
        guide_map = {}
        if m_det:
            for p in re.split(r'\n(?=\*\s+\*\*Câu\s+\d+)', m_det.group(0)):
                mg = re.match(r'\*\s+\*\*Câu\s+(\d+)[^*]*\*\*\s*(.*)', p, flags=re.S)
                if mg:
                    guide_map[int(mg.group(1))] = re.sub(r'</details>\s*$', '', mg.group(2)).strip()

        body = sec[:m_det.start()] if m_det else sec
        for qb in re.split(r'\n(?=### Câu\s+\d+)', body):
            mq = re.match(r'### Câu\s+(\d+)\s*([🟢🟡🔴])?\s*(?:\(([^)]+)\))?\s*\n(.*)', qb, flags=re.S)
            if not mq:
                continue
            num = int(mq.group(1))
            diff_icon = mq.group(2)
            meta = mq.group(3) or ''
            diff = 'hard' if diff_icon == '🔴' else ('medium' if diff_icon == '🟡' else 'easy')
            m_pts = re.search(r'(\d+(?:[.,]\d+)?)\s*điểm', meta)
            pts = float(m_pts.group(1).replace(',', '.')) if m_pts else 3.0
            essays.append({
                'id': eid,
                'chapter': ch_label,
                'chapterTitle': ch_title,
                'title': f'Câu {num}' + (f' ({meta})' if meta else ''),
                'difficulty': diff,
                'points': pts,
                'prompt': mq.group(4).strip(),
                'guide': guide_map.get(num, '')
            })
            eid += 1
    return essays


def parse_mock_exam(path):
    if not os.path.isfile(path):
        return {'durationMinutes': 90, 'mcqs': [], 'essays': []}
    text = open(path, encoding='utf-8').read()
    m_det = re.search(r'<details>.*?</details>', text, flags=re.S)
    det_text = m_det.group(0) if m_det else ''
    body = text[:m_det.start()] if m_det else text

    mcq_ans = {}
    m_row = re.search(r'\|\s*\*\*Đáp án\*\*\s*\|([^\n]+)', det_text)
    if m_row:
        cells = [re.sub(r'\*', '', c).strip() for c in m_row.group(1).strip().strip('|').split('|')]
        for i, c in enumerate(cells, 1):
            mcq_ans[i] = c

    p1_match = re.search(r'## PHẦN I:.*?(?=## PHẦN II:)', body, flags=re.S)
    mcqs = []
    if p1_match:
        for qb in re.split(r'\n(?=\*\*Câu\s+\d+)', p1_match.group(0)):
            mq = re.match(r'\*\*Câu\s+(\d+)\.\*\*\s*(.*)', qb, flags=re.S)
            if not mq:
                continue
            num = int(mq.group(1))
            rest = mq.group(2).strip()
            opt_lines = re.findall(r'^\*\s+([A-D])\.\s+(.*)$', rest, flags=re.M)
            first_opt = re.search(r'^\*\s+A\.\s+', rest, flags=re.M)
            stem = rest[:first_opt.start()].strip() if first_opt else rest
            mcqs.append({
                'id': num,
                'question': stem,
                'options': {k: v.strip() for k, v in opt_lines},
                'answer': mcq_ans.get(num, ''),
                'points': 0.25
            })

    essay_guides = {}
    for p in re.split(r'\n(?=\*\s+\*\*Câu\s+\d+)', det_text):
        mg = re.match(r'\*\s+\*\*Câu\s+(\d+)[^*]*\*\*\s*(.*)', p, flags=re.S)
        if mg:
            essay_guides[int(mg.group(1))] = re.sub(r'</details>\s*$', '', mg.group(2)).strip()

    p2_match = re.search(r'## PHẦN II:.*', body, flags=re.S)
    essays = []
    if p2_match:
        for qb in re.split(r'\n(?=### Câu\s+\d+)', p2_match.group(0)):
            mq = re.match(r'### Câu\s+(\d+)\s*\(([^)]+)\)\s*\n(.*)', qb, flags=re.S)
            if not mq:
                continue
            num = int(mq.group(1))
            meta = mq.group(2)
            m_pts = re.search(r'(\d+(?:[.,]\d+)?)\s*điểm', meta)
            pts = float(m_pts.group(1).replace(',', '.')) if m_pts else 1.5
            essays.append({
                'id': num,
                'title': f'Câu {num} ({meta})',
                'points': pts,
                'prompt': mq.group(3).strip(),
                'guide': essay_guides.get(num, '')
            })

    return {'durationMinutes': 90, 'mcqs': mcqs, 'essays': essays}


def parse_outline(path):
    if not os.path.isfile(path):
        return []
    text = open(path, encoding='utf-8').read()
    chapters = []
    for sec in re.split(r'\n(?=## BÀI\s+\d+)', text):
        m = re.match(r'## (BÀI\s+\d+\.[^\n]+)\n(.*)', sec, flags=re.S)
        if m:
            chapters.append({'title': m.group(1).strip(), 'content': m.group(2).strip()})
    return chapters


def main():
    cauhoi_qs, cauhoi_sets = parse_cauhoi_folder(CAUHOI_DIR)
    ontap_qs = parse_quiz_md(os.path.join(ON_TAP_DIR, '01_BAI_THI_QUIZ_THEO_CHUONG.md'))
    essays = parse_essay_md(os.path.join(ON_TAP_DIR, '02_BAI_THI_TU_LUAN_THEO_CHUONG.md'))
    mock_exam = parse_mock_exam(os.path.join(ON_TAP_DIR, '03_DE_THI_THU_CUOI_KY_TONG_HOP.md'))
    outline = parse_outline(os.path.join(ON_TAP_DIR, '00_DE_CUONG_ON_TAP.md'))

    data = {
        'cauhoiSets': cauhoi_sets,
        'quizzes': cauhoi_qs + ontap_qs,
        'essays': essays,
        'mockExam': mock_exam,
        'outline': outline
    }

    out_path = os.path.join(WEB_DIR, 'data.js')
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write('window.ANM_DATA = ' + json.dumps(data, ensure_ascii=False) + ';\n')

    print(f'[build_data] cauhoi/: {len(cauhoi_qs)} câu ({len(cauhoi_sets)} file)')
    for s in cauhoi_sets:
        print(f'   - {s["chapter"]}: {s["title"]} ({s["count"]} câu)')
    print(f'[build_data] on_tap/: {len(ontap_qs)} câu quiz, {len(essays)} câu tự luận')
    print(f'[build_data] Tổng cộng Quiz: {len(data["quizzes"])} câu')


if __name__ == '__main__':
    main()
