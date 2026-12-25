import os, re, subprocess, time, json
from PIL import Image
import uiautomator2 as u2

PKG = "com.instinct.mushaf"
os.makedirs("out", exist_ok=True)


def sh(c):
    return subprocess.run(c, shell=True, capture_output=True, text=True).stdout


d = u2.connect()


def save(name):
    im = d.screenshot()
    im.save("out/%s.png" % name)
    print("SHOT", name, flush=True)
    return im


def hier(tag):
    try:
        h = d.dump_hierarchy()
        open("out/hier_%s.xml" % tag, "w").write(h)
        return re.findall(r'text="([^"]*)"', h)
    except Exception as e:
        return [str(e)]


def pages_count():
    out = sh("adb shell find /data/data/%s -name 'p*.webp' 2>/dev/null | wc -l" % PKG).strip()
    try:
        return int(out)
    except Exception:
        return -1


print("SDK", sh("adb shell getprop ro.build.version.sdk").strip(), flush=True)
sh("adb root")
time.sleep(4)
sh("adb wait-for-device")
print("PAGES at start", pages_count(), flush=True)

sh("adb logcat -c")
sh("adb shell monkey -p %s -c android.intent.category.LAUNCHER 1" % PKG)
time.sleep(12)
save("00_launch")
print("TEXTS launch", json.dumps(hier("launch")[:40], ensure_ascii=False), flush=True)

done = False
for i in range(70):
    time.sleep(30)
    n = pages_count()
    print("PROGRESS", i, "pages", n, flush=True)
    if i % 4 == 0:
        save("01_progress_%02d" % i)
        print("TEXTS p%d" % i, json.dumps(hier("p%02d" % i)[:30], ensure_ascii=False), flush=True)
    if n >= 604:
        done = True
        break

print("DONE_DOWNLOAD", done, "pages", pages_count(), flush=True)
time.sleep(8)
save("10_page_after_download")
print("TEXTS after", json.dumps(hier("after")[:60], ensure_ascii=False), flush=True)


def click_text(t):
    el = d(text=t)
    if not el.exists(timeout=3):
        return False
    el.click()
    return True


def click_contains(t):
    el = d(textContains=t)
    if not el.exists(timeout=2):
        return False
    el.click()
    return True


def ar(n):
    return str(n).translate(str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩"))


# open the index and jump to specific pages, then screenshot
def goto(num):
    for label in ["الفهرس", "فهرس", "السور"]:
        if click_text(label):
            break
    time.sleep(3)
    for cand in ["صفحة " + ar(num), "صفحة " + str(num), ar(num)]:
        el = d(text=cand)
        if el.exists(timeout=2):
            el.click()
            time.sleep(4)
            return True
    try:
        d(scrollable=True).scroll.to(text="صفحة " + ar(num))
        el = d(text="صفحة " + ar(num))
        if el.exists(timeout=2):
            el.click()
            time.sleep(4)
            return True
    except Exception as e:
        print("goto scroll fail", repr(e)[:200], flush=True)
    return False


for p in [2, 3, 100, 604]:
    ok = goto(p)
    print("GOTO", p, ok, flush=True)
    save("20_page_%03d" % p)
    print("TEXTS page%d" % p, json.dumps(hier("page%03d" % p)[:40], ensure_ascii=False), flush=True)

# swipe test: next page should be the next mushaf page (RTL: swipe left->right)
w, h = d.window_size()
d.swipe(int(0.2 * w), int(0.5 * h), int(0.8 * w), int(0.5 * h), 0.2)
time.sleep(3)
save("30_after_swipe_next")
d.swipe(int(0.8 * w), int(0.5 * h), int(0.2 * w), int(0.5 * h), 0.2)
time.sleep(3)
save("31_after_swipe_back")

sh("adb logcat -d > out/logcat_full.txt")
sh("adb logcat -d | grep -iE 'github|drive|usercontent|PagePack|pack|FATAL|AndroidRuntime' > out/logcat_filtered.txt")
sh("adb shell dumpsys meminfo %s > out/meminfo.txt" % PKG)
print("ALLDONE", flush=True)
