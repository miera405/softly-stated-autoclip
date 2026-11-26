#!/usr/bin/env python3
"""
autoclip: knipt stiltes uit een talking-head video, maakt hem verticaal (9:16)
en brandt woord-voor-woord ondertitels erin.

Gebruik:
  python3 autoclip.py input.mov [--out output.mp4] [--format 9x16|origineel]
                      [--font Tanker] [--fontdir ./fonts] [--fix fixes.txt]

fixes.txt: per regel "fout => goed", bv.  AI-report => AI-rapport
"""
import argparse, json, os, re, subprocess, sys, tempfile, wave
import numpy as np

GAP_KEEP = 0.30     # pauzes korter dan dit blijven staan (natuurlijk ritme)
PAD = 0.12          # marge voor en na spraak, zodat woorden niet afgekapt worden
MAX_WORDS = 3       # woorden per ondertitelblok
HIGHLIGHT = "&H8AA8F7&"   # fraîche pêche (ASS kleur in BGR): #F7A88A
WHITE = "&H00FFFFFF&"


def run(cmd):
    subprocess.run(cmd, check=True)


def probe(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0",
                                   "-show_entries", "stream=width,height:stream_side_data=rotation",
                                   "-of", "json", path])
    s = json.loads(out)["streams"][0]
    w, h = s["width"], s["height"]
    rot = 0
    for sd in s.get("side_data_list", []):
        rot = int(sd.get("rotation", 0))
    if abs(rot) in (90, 270):
        w, h = h, w
    return w, h


def transcribe(path, model_size, language):
    from faster_whisper import WhisperModel
    with tempfile.TemporaryDirectory() as td:
        wav = os.path.join(td, "a.wav")
        run(["ffmpeg", "-v", "error", "-y", "-i", path, "-vn", "-ac", "1", "-ar", "16000", wav])
        wf = wave.open(wav)
        audio = np.frombuffer(wf.readframes(wf.getnframes()), np.int16).astype(np.float32) / 32768
        dur = wf.getnframes() / 16000
    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    segs, _ = model.transcribe(audio, language=language, word_timestamps=True)
    words = []
    for s in segs:
        for w in s.words:
            t = w.word.strip()
            if not t:
                continue
            # losse stukjes als "-report" aan vorige woord plakken
            if t.startswith("-") and words:
                words[-1]["w"] += t
                words[-1]["e"] = w.end
                continue
            words.append({"w": t, "s": w.start, "e": w.end})
    return words, dur


def keep_ranges(words, dur):
    ranges = []
    for w in words:
        s, e = max(0, w["s"] - PAD), min(dur, w["e"] + PAD)
        if ranges and s - ranges[-1][1] < GAP_KEEP:
            ranges[-1][1] = max(ranges[-1][1], e)
        else:
            ranges.append([s, e])
    return ranges


def remap(t, ranges):
    """Tijd in origineel -> tijd in geknipte video."""
    acc = 0.0
    for s, e in ranges:
        if t < s:
            return acc
        if t <= e:
            return acc + (t - s)
        acc += e - s
    return acc


def ass_time(t):
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def build_ass(words, ranges, W, H, font, path):
    # Meta safe zones: 9:16 -> onderste 35% en zijkanten 6% vrijhouden; feed (4:5) -> ~10% rondom
    if H / W > 1.5:
        fs, marginv, marginh = int(W * 0.115), int(H * 0.36), int(W * 0.08)
    else:
        fs, marginv, marginh = int(W * 0.09), int(H * 0.13), int(W * 0.12)
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,{font},{fs},{WHITE},{WHITE},&H40000000,&H80000000,0,0,0,0,100,100,1,0,1,{max(2, fs//14)},{max(1, fs//22)},2,{marginh},{marginh},{marginv},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    # blokken van MAX_WORDS woorden, breek ook na leestekens
    blocks, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= MAX_WORDS or re.search(r"[.,!?;:]$", w["w"]):
            blocks.append(cur); cur = []
    if cur:
        blocks.append(cur)
    for bi, b in enumerate(blocks):
        bend = remap(blocks[bi + 1][0]["s"], ranges) if bi + 1 < len(blocks) else remap(b[-1]["e"], ranges) + 0.3
        for i, w in enumerate(b):
            st = remap(w["s"], ranges)
            en = remap(b[i + 1]["s"], ranges) if i + 1 < len(b) else bend
            if en <= st:
                continue
            txt = " ".join(
                (("{\\c" + HIGHLIGHT + "}") if j == i else ("{\\c" + WHITE + "}")) +
                re.sub(r"[.,;:]$", "", x["w"]).upper()
                for j, x in enumerate(b))
            lines.append(f"Dialogue: 0,{ass_time(st)},{ass_time(en)},Cap,,0,0,0,,{txt}")
    with open(path, "w", encoding="utf-8") as f:
        f.write(head + "\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("--out")
    ap.add_argument("--format", default="alle", choices=["alle", "9x16", "4x5", "origineel"])
    ap.add_argument("--font", default="Tanker")
    ap.add_argument("--fontdir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts"))
    ap.add_argument("--fix")
    ap.add_argument("--model", default="small")
    ap.add_argument("--lang", default="nl")
    a = ap.parse_args()
    out = a.out or os.path.splitext(a.input)[0] + "_clip.mp4"

    print("1/3 Transcriberen...")
    words, dur = transcribe(a.input, a.model, a.lang)
    if a.fix and os.path.exists(a.fix):
        for line in open(a.fix, encoding="utf-8"):
            if "=>" in line:
                bad, good = [x.strip() for x in line.split("=>", 1)]
                for w in words:
                    if w["w"].strip(".,!?").lower() == bad.lower():
                        w["w"] = w["w"].replace(w["w"].strip(".,!?"), good)
    ranges = keep_ranges(words, dur)
    kept = sum(e - s for s, e in ranges)
    print(f"   {dur:.1f}s -> {kept:.1f}s ({len(ranges)} stukken)")

    W0, H0 = probe(a.input)
    formats = ["9x16", "4x5"] if a.format == "alle" else [a.format]
    base = os.path.splitext(out)[0]
    for fmt in formats:
        if fmt == "origineel":
            W, H = W0 - W0 % 2, H0 - H0 % 2
            vf_frame = f"scale={W}:{H}"
        else:
            rw, rh = (9, 16) if fmt == "9x16" else (4, 5)
            # Meta raadt 1440x2560 aan voor Reels/Stories, maar alleen zinvol bij genoeg bronresolutie
            if fmt == "9x16":
                W, H = (1440, 2560) if min(W0, H0) >= 1440 and H0 > W0 else (1080, 1920)
            else:
                W, H = 1080, 1350
            if W0 / H0 > rw / rh:   # bron is breder: zijkanten eraf
                cw, ch = int(H0 * rw / rh) // 2 * 2, H0
            else:                   # bron is hoger: boven/onder eraf (iets hoger, gezicht zit meestal boven)
                cw, ch = W0, int(W0 * rh / rw) // 2 * 2
            vf_frame = f"crop={cw}:{ch}:(iw-{cw})/2:(ih-{ch})*0.4,scale={W}:{H}"
            if cw < W * 0.75:
                print(f"   let op: bron is maar {cw}px breed na bijsnijden, wordt opgeschaald naar {W}px. Film verticaal voor scherper beeld.")
        fout = f"{base}_{fmt}.mp4" if len(formats) > 1 else out
        with tempfile.TemporaryDirectory() as td:
            ass = os.path.join(td, "subs.ass")
            build_ass(words, ranges, W, H, a.font, ass)
            print(f"2/3 Knippen + 3/3 ondertitels branden ({fmt})...")
            parts = []
            for i, (s0, e) in enumerate(ranges):
                parts.append(f"[0:v]trim={s0:.3f}:{e:.3f},setpts=PTS-STARTPTS[v{i}];"
                             f"[0:a]atrim={s0:.3f}:{e:.3f},asetpts=PTS-STARTPTS,"
                             f"afade=t=in:d=0.02,afade=t=out:st={max(0,e-s0-0.02):.3f}:d=0.02[a{i}];")
            cat = "".join(f"[v{i}][a{i}]" for i in range(len(ranges)))
            fc = "".join(parts) + f"{cat}concat=n={len(ranges)}:v=1:a=1[vc][ac];" \
                 f"[vc]{vf_frame},ass={ass}:fontsdir={a.fontdir}[vo]"
            run(["ffmpeg", "-v", "error", "-stats", "-y", "-i", a.input, "-filter_complex", fc,
                 "-map", "[vo]", "-map", "[ac]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                 "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", fout])
        print("Klaar:", fout)


if __name__ == "__main__":
    main()
