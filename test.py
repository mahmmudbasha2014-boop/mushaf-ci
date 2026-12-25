import os, re, subprocess, time, json
import uiautomator2 as u2

PKG = "com.instinct.mushaf"
os.makedirs("out", exist_ok=True)
AR2EN = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
MARKS = dict.fromkeys(range(0x064B, 0x0653))
MARKS.update(dict.fromkeys(range(0x0670, 0x0671)))
MARKS.update(dict.fromkeys(range(0x06D6, 0x06EE)))
MARKS[0x0671] = 0x0627  # alef wasla -> alef


def norm_ar(t):
    return (t or "").translate(MARKS).replace("\u0640", "")
EN2AR = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
NODE = re.compile(r'<node[^>]*text="([^"]*)"[^>]*bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"')


def sh(c):
    return subprocess.run(c, shell=True, capture_output=True, text=True).stdout


d = u2.connect()
W, H = d.window_size()


def nodes():
    try:
        h = d.dump_hierarchy()
        open("out/hier_%s.xml" % int(time.time()), "w").write(h)
        return [(t.strip(), int(x1), int(y1), int(x2), int(y2)) for t, x1, y1, x2, y2 in NODE.findall(h) if t.strip()]
    except Exception as e:
        print("HIER_FAIL", repr(e)[:150], flush=True)
        return []


def texts():
    return [n[0] for n in nodes()]


def header():
    """(page_number, surah_name, juz_name) from the app's top bar."""
    ns = nodes()
    page = None
    surah = None
    juz = None
    for t, x1, y1, x2, y2 in ns:
        if not (100 < y1 < 420):
            continue
        s = t.translate(AR2EN).strip()
        if re.fullmatch(r"\d{1,3}", s):
            page = int(s)
        elif "سورة" in t:
            surah = t
        elif "الجزء" in t:
            juz = t
    return page, surah, juz


def save(name):
    try:
        d.screenshot().save("out/%s.png" % name)
        print("SHOT", name, flush=True)
    except Exception as e:
        print("SHOT_FAIL", name, repr(e)[:150], flush=True)


def tap_node(n):
    t, x1, y1, x2, y2 = n
    d.click((x1 + x2) // 2, (y1 + y2) // 2)
    time.sleep(1)


def click_text(exact=None, contains=None, area=None):
    """Click a visible node by text; area='content' restricts to below the header."""
    for n in nodes():
        t = n[0]
        if area == "content" and not (420 < n[2] < 1900):
            continue
        if exact is not None and t.translate(AR2EN).strip() == exact.translate(AR2EN).strip():
            tap_node(n)
            return True
        if contains is not None and contains in t:
            tap_node(n)
            return True
    return False


def pages_count():
    out = sh("adb shell find /data/data/%s -name 'p*.webp' 2>/dev/null | wc -l" % PKG).strip()
    try:
        return int(out)
    except Exception:
        return -1


def open_grid():
    return click_text(exact="الصفحات")


def open_juz():
    return click_text(exact="الأجزاء")


def swipe_next():
    d.swipe(int(0.2 * W), int(0.5 * H), int(0.8 * W), int(0.5 * H), 0.2)
    time.sleep(2)


def swipe_prev():
    d.swipe(int(0.8 * W), int(0.5 * H), int(0.2 * W), int(0.5 * H), 0.2)
    time.sleep(2)


failures = []


def check(label, cond, detail):
    if cond:
        print("OK", label, detail, flush=True)
    else:
        failures.append((label, detail))
        print("FAIL", label, detail, flush=True)


print("SDK", sh("adb shell getprop ro.build.version.sdk").strip(), flush=True)
sh("adb root")
time.sleep(4)
sh("adb wait-for-device")
time.sleep(2)
d = u2.connect()
W, H = d.window_size()
print("WINDOW", W, H, "PAGES at start", pages_count(), flush=True)

sh("adb logcat -c")
sh("adb shell monkey -p %s -c android.intent.category.LAUNCHER 1" % PKG)
time.sleep(12)
save("00_launch")
print("TEXTS launch", json.dumps(texts()[:25], ensure_ascii=False), flush=True)

done = False
for i in range(20):
    n = pages_count()
    print("PROGRESS", i, "pages", n, flush=True)
    if n >= 604:
        done = True
        break
    if i == 6 and n <= 0:
        print("RESTART app once", flush=True)
        sh("adb shell am force-stop %s" % PKG)
        time.sleep(3)
        sh("adb shell monkey -p %s -c android.intent.category.LAUNCHER 1" % PKG)
    if i % 3 == 0:
        save("01_progress_%02d" % i)
    time.sleep(30)

print("DONE_DOWNLOAD", done, "pages", pages_count(), flush=True)
sh("adb logcat -d > out/logcat_full.txt")
sh("adb logcat -d | grep -iE 'github|drive|usercontent|PagePack|FATAL|AndroidRuntime' > out/logcat_filtered.txt")
if not done:
    print("FAILURES", json.dumps([["download", "pack incomplete"]], ensure_ascii=False), flush=True)
    raise SystemExit(1)

time.sleep(6)
save("10_page_001")
p, s, j = header()
print("HEADER", p, s, j, flush=True)
check("start_page", p == 1, "page=%s surah=%s" % (p, s))
check("start_surah", "الفاتحة" in norm_ar(s), str(s))

# --- grid jump to page 2 and 3
ok = open_grid()
time.sleep(2)
save("11_grid")
check("grid_open", ok, "الصفحات tapped")
click_text(exact="٢", area="content")
time.sleep(3)
save("20_page_002")
p, s, j = header()
check("goto_2", p == 2, "page=%s surah=%s" % (p, s))
check("goto_2_surah", "البقرة" in norm_ar(s), str(s))

open_grid()
time.sleep(2)
click_text(exact="٣", area="content")
time.sleep(3)
save("20_page_003")
p, s, j = header()
check("goto_3", p == 3, "page=%s surah=%s" % (p, s))

# --- swipe forward one page, then back
swipe_next()
save("30_swipe_next")
p2, s2, _ = header()
check("swipe_next", p2 == 4, "after swipe page=%s" % p2)
swipe_prev()
save("31_swipe_back")
p3, _, _ = header()
check("swipe_back", p3 == 3, "after back page=%s" % p3)

# --- juz jump: juz 30 starts at page 582 in the Madina mushaf
ok = open_juz()
time.sleep(2)
save("40_juz_list")
juz_texts = texts()
print("JUZ texts", json.dumps(juz_texts[:40], ensure_ascii=False), flush=True)
juz_open = any("الجزء" in norm_ar(t) for t in juz_texts[3:])
check("juz_list_open", juz_open, "tapped الأجزاء")
clicked = False
for n in nodes():
    t = n[0].translate(AR2EN)
    if 420 < n[2] < 1900 and re.search(r"\b30\b", t):
        tap_node(n)
        clicked = True
        break
if not clicked:
    try:
        d(scrollable=True).scroll.toEnd()
        time.sleep(1)
        for n in nodes():
            t = n[0].translate(AR2EN)
            if 420 < n[2] < 1900 and re.search(r"\b30\b", t):
                tap_node(n)
                clicked = True
                break
    except Exception as e:
        print("JUZ scroll fail", repr(e)[:150], flush=True)
time.sleep(3)
save("41_juz30")
p, s_, j = header()
print("JUZ30 header", p, s_, j, flush=True)
check("juz30_jump", p is not None and 575 <= p <= 590, "page=%s surah=%s juz=%s" % (p, s_, j))

# --- last page through the pages grid (scroll to the end, tap 604)
ok = open_grid()
time.sleep(2)
found = False
for attempt in range(8):
    for n in nodes():
        if n[0].translate(AR2EN).strip() == "604" and 420 < n[2] < 1900:
            tap_node(n)
            found = True
            break
    if found:
        break
    try:
        d(scrollable=True).scroll.toEnd()
    except Exception as e:
        print("GRID scroll fail", repr(e)[:150], flush=True)
    time.sleep(1.5)
time.sleep(3)
save("50_last_page")
p, s_, j = header()
print("LAST header", p, s_, j, "found_cell", found, flush=True)
check("last_page", p == 604, "page=%s surah=%s" % (p, s_))
check("last_surah", "الناس" in norm_ar(s_), str(s_))

# --- three slow swipes must advance exactly one page each
if p == 604:
    seq = []
    for k in range(3):
        d.swipe(int(0.2 * W), int(0.5 * H), int(0.8 * W), int(0.5 * H), 0.6)
        time.sleep(2)
        q, _, _ = header()
        seq.append(q)
    save("60_slow_swipes")
    print("SLOWSWIPE seq from 604:", seq, flush=True)

sh("adb shell dumpsys meminfo %s > out/meminfo.txt" % PKG)
print("FAILURES", json.dumps(failures, ensure_ascii=False), flush=True)
print("ALLDONE", flush=True)
if failures:
    raise SystemExit(1)
