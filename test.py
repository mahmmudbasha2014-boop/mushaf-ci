import os, re, subprocess, time, json
from PIL import Image
import uiautomator2 as u2

PKG = "com.instinct.mushaf"
os.makedirs("out", exist_ok=True)
AR2EN = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def sh(c):
    return subprocess.run(c, shell=True, capture_output=True, text=True).stdout


d = u2.connect()


def save(name):
    im = d.screenshot()
    im.save("out/%s.png" % name)
    print("SHOT", name, flush=True)
    return im


def texts():
    try:
        h = d.dump_hierarchy()
        open("out/hier_%s.xml" % int(time.time()), "w").write(h)
        return [t for t in re.findall(r'text="([^"]*)"', h) if t.strip()]
    except Exception as e:
        return ["ERR " + str(e)]


def pages_count():
    out = sh("adb shell find /data/data/%s -name 'p*.webp' 2>/dev/null | wc -l" % PKG).strip()
    try:
        return int(out)
    except Exception:
        return -1


def shown_page():
    """Page number the app's top bar is showing, as an int, or None."""
    nums = []
    for t in texts():
        s = t.translate(AR2EN).strip()
        if re.fullmatch(r"\d{1,3}", s):
            nums.append(int(s))
    if not nums:
        return None
    # the top bar page number is the smallest of the header numbers on screen
    return min(nums)


def click_text(t):
    el = d(text=t)
    if not el.exists(timeout=3):
        return False
    el.click()
    return True


def open_index():
    for label in ["الفهرس", "فهرس", "السور"]:
        if click_text(label):
            time.sleep(3)
            return True
    return False


def goto(target):
    """Jump to a page through the index and PROVE the app landed on it."""
    if not open_index():
        raise AssertionError("index tab not found")
    want = str(target).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))
    row = d(text="صفحة " + want)
    if not row.exists(timeout=3):
        for _ in range(12):
            try:
                d(scrollable=True).scroll.to(text="صفحة " + want)
            except Exception:
                pass
            if d(text="صفحة " + want).exists(timeout=1):
                break
    row = d(text="صفحة " + want)
    if not row.exists(timeout=2):
        raise AssertionError("index row for page %d not found" % target)
    row.click()
    time.sleep(4)
    got = shown_page()
    if got != target:
        raise AssertionError("asked for page %d, app shows %s" % (target, got))
    return got


print("SDK", sh("adb shell getprop ro.build.version.sdk").strip(), flush=True)
sh("adb root")
time.sleep(4)
sh("adb wait-for-device")
print("PAGES at start", pages_count(), flush=True)

sh("adb logcat -c")
sh("adb shell monkey -p %s -c android.intent.category.LAUNCHER 1" % PKG)
time.sleep(12)
save("00_launch")
print("TEXTS launch", json.dumps(texts()[:40], ensure_ascii=False), flush=True)

done = False
for i in range(70):
    time.sleep(30)
    n = pages_count()
    print("PROGRESS", i, "pages", n, flush=True)
    if i % 4 == 0:
        save("01_progress_%02d" % i)
    if n >= 604:
        done = True
        break
print("DONE_DOWNLOAD", done, "pages", pages_count(), flush=True)
if not done:
    raise SystemExit("pack did not finish downloading")

time.sleep(8)
save("10_page_after_download")
print("TEXTS after", json.dumps(texts()[:40], ensure_ascii=False), flush=True)
print("PAGE shown at start", shown_page(), flush=True)

failures = []
for p in [2, 3, 100, 604]:
    try:
        got = goto(p)
        save("20_page_%03d" % p)
        print("GOTO_OK", p, "verified top bar =", got, flush=True)
    except Exception as e:
        failures.append((p, repr(e)[:200]))
        save("29_goto_failed_%03d" % p)
        print("GOTO_FAIL", p, repr(e)[:200], flush=True)

# swipe: one swipe must move exactly one page, and back must return
try:
    before = shown_page()
    w, h = d.window_size()
    d.swipe(int(0.2 * w), int(0.5 * h), int(0.8 * w), int(0.5 * h), 0.2)
    time.sleep(3)
    after = shown_page()
    save("30_after_swipe_next")
    d.swipe(int(0.8 * w), int(0.5 * h), int(0.2 * w), int(0.5 * h), 0.2)
    time.sleep(3)
    back = shown_page()
    save("31_after_swipe_back")
    print("SWIPE before=%s after=%s back=%s" % (before, after, back), flush=True)
    if before is None or after is None:
        failures.append(("swipe", "page number unreadable"))
    elif after != before + 1:
        failures.append(("swipe_next", "expected %d got %d" % (before + 1, after)))
    elif back != before:
        failures.append(("swipe_back", "expected %d got %d" % (before, back)))
except Exception as e:
    failures.append(("swipe", repr(e)[:200]))

sh("adb logcat -d > out/logcat_full.txt")
sh("adb logcat -d | grep -iE 'github|drive|usercontent|PagePack|FATAL|AndroidRuntime' > out/logcat_filtered.txt")
sh("adb shell dumpsys meminfo %s > out/meminfo.txt" % PKG)
print("FAILURES", json.dumps(failures, ensure_ascii=False), flush=True)
print("ALLDONE", flush=True)
if failures:
    raise SystemExit(1)
