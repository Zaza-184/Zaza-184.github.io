#!/usr/bin/env python3
"""المرحلة 5-ب: (1) ثبات شريط الأقسام وقت السكرول  (2) مواعيد العمل في «اتصل بنا».
التشغيل:  python -I tests/test_phase5b.py   (محتاج: pip install playwright && playwright install chromium)
بيشغّل الموقع على سيرفر مؤقت من نفس الفولدر ومش بيلمس بيانات حقيقية.
لو الموقع في مكان تاني: ZAZA_SITE=/path/to/site python -I tests/test_phase5b.py"""
import os, sys, threading, http.server, functools, pathlib, json, datetime
from playwright.sync_api import sync_playwright

SITE = pathlib.Path(os.environ.get('ZAZA_SITE') or pathlib.Path(__file__).resolve().parent.parent)
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a, **k): pass


H = functools.partial(Q, directory=str(SITE))
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{srv.server_address[1]}/index.html'
fails = []
UTC = datetime.timezone.utc


def ok(c, msg):
    print(('ok   ' if c else 'FAIL ') + msg)
    if not c: fails.append(msg)


def cairo(y, mo, d, h, m=0):
    """وقت بتوقيت القاهرة (UTC+2 في نوفمبر) كـ UTC"""
    return datetime.datetime(y, mo, d, h, m, tzinfo=UTC) - datetime.timedelta(hours=2)


def mk(b, live=None, when=None, catalog_hours=None, w=390, h=844, mobile=True):
    ctx = b.new_context(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile, locale='ar-EG')
    pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script("try{sessionStorage.zi=1}catch(e){}")
    pg.route('**/data/live.json*', lambda r: r.fulfill(status=200, content_type='application/json', body=json.dumps(live or {})))
    if catalog_hours is not None:
        def cat(route):
            r = route.fetch(); body = r.text()
            import re
            body2 = re.sub(r'"hours":\s*"[^"]*"', '"hours": ' + json.dumps(catalog_hours, ensure_ascii=False), body, count=1)
            route.fulfill(response=r, body=body2)
        pg.route('**/data/catalog.js*', cat)
    if when: pg.clock.install(time=when)
    pg.goto(URL); pg.wait_for_selector('#home .tile'); pg.wait_for_timeout(300)
    return ctx, pg, errs


def hours_text(pg):
    pg.evaluate("document.querySelector('#ct').open&&document.querySelector('#ct').close()")
    pg.locator('.zb button[data-z=c]').click(); pg.wait_for_timeout(250)
    return pg.evaluate("document.querySelector('#hw').innerText.replace(/\\n+/g,' | ')")


RANGE = {'cfg': {'hours': {'mode': 'range', 'from': '14:30', 'to': '23:30', 'off': 'الجمعة', 'text': 'كل يوم من 2:30 م إلى 11:30 م، الجمعة إجازة'}}}

with sync_playwright() as p:
    b = p.chromium.launch()

    # ---------- 1) الشريط ----------
    ctx, pg, errs = mk(b)
    tid = pg.evaluate("[...document.querySelectorAll('.tile[data-t]')].find(x=>x.textContent.includes('معدّل')).dataset.t")
    pg.evaluate(f"location.hash='{tid}'"); pg.wait_for_timeout(900)
    pg.evaluate("""window.__t=[];window.__s=[];const bar=document.querySelector('#bar');new MutationObserver(()=>__t.push(bar.classList.contains('cmp'))).observe(bar,{attributes:true,attributeFilter:['class']});new MutationObserver(()=>__s.push(document.body.classList.contains('sdn'))).observe(document.body,{attributes:true,attributeFilter:['class']})""")
    top_h = pg.evaluate("document.querySelector('#bar').offsetHeight")
    ok(pg.evaluate("document.querySelectorAll('#tabs button').length") >= 2 and pg.evaluate("getComputedStyle(document.querySelector('#tabs')).visibility") == 'visible', 'الشريط في أول الصفحة: التبويبات ظاهرة')
    for i in range(10):
        pg.mouse.move(195, 500); pg.mouse.wheel(0, 60); pg.wait_for_timeout(60)
    pg.wait_for_timeout(700)
    n = len(pg.evaluate('__t'))
    ok(n == 1 and pg.evaluate('__t')[0] is True, f'نزول بطيء: الشريط اتصغّر مرة واحدة بس (اتبدّل {n})')
    ok(pg.evaluate("document.querySelector('#bar').offsetHeight") == top_h, 'ارتفاع الشريط في الصفحة ثابت وهو مصغّر (مفيش قفزة في المحتوى)')
    ok(pg.evaluate("getComputedStyle(document.querySelector('#tabs')).visibility") == 'hidden', 'التبويبات مخفية وهو مصغّر (مش بتاخد تاب/لمس)')
    ch = pg.evaluate("parseInt(document.querySelector('#bar').style.getPropertyValue('--ch'))")
    ok(30 <= ch <= 70, f'ارتفاع الجزء المخفي اتقاس ({ch}px)')
    # اللمس في المنطقة اللي كانت فيها التبويبات لازم يوصل للكارت مش للشريط
    hit = pg.evaluate("""(()=>{const r=document.querySelector('#bar').getBoundingClientRect(),e=document.elementFromPoint(100,r.bottom-12);return e&&e.closest('.card')?'card':(e&&e.closest('#bar')?'bar':(e&&e.tagName))})()""")
    ok(hit == 'card', f'اللمس تحت الشريط المصغّر بيوصل للكارت ({hit})')
    ok(pg.evaluate("document.elementFromPoint(40,24).closest('#back,#ttl,#flt,#sbt,#bar')!==null"), 'زرار الرجوع لسه شغّال وهو مصغّر')
    # رجوع لفوق: لازم يرجّع التبويبات بحركة واحدة
    pg.evaluate('__t.length=0')
    for i in range(4):
        pg.mouse.wheel(0, -50); pg.wait_for_timeout(60)
    pg.wait_for_timeout(600)
    n = len(pg.evaluate('__t'))
    ok(n == 1 and pg.evaluate('__t')[0] is False, f'سكرول لفوق: الشريط رجع مرة واحدة (اتبدّل {n})')
    ok(pg.evaluate("getComputedStyle(document.querySelector('#tabs')).visibility") == 'visible', 'التبويبات رجعت ظاهرة')
    # لحد آخر الصفحة
    pg.evaluate('__t.length=0;__s.length=0')
    for i in range(60):
        pg.mouse.wheel(0, 400); pg.wait_for_timeout(35)
    pg.wait_for_timeout(1200)
    ok(pg.evaluate('innerHeight+scrollY>=document.documentElement.scrollHeight-3'), 'وصلنا آخر الصفحة')
    ok(len(pg.evaluate('__t')) <= 1, f'عند آخر الصفحة الشريط مبيرتعشش (اتبدّل {len(pg.evaluate("__t"))})')
    ok(len(pg.evaluate('__s')) <= 3, f'التنقل السفلي مبيرتعشش (اتبدّل {len(pg.evaluate("__s"))})')
    pg.evaluate('__t.length=0'); pg.wait_for_timeout(1500)
    ok(len(pg.evaluate('__t')) == 0, 'من غير لمس: مفيش تبديل لوحده')
    # فوق خالص: لازم يرجع كامل
    pg.evaluate("scrollTo(0,0)"); pg.wait_for_timeout(500)
    ok(not pg.evaluate("document.querySelector('#bar').classList.contains('cmp')"), 'فوق خالص الشريط كامل')
    # بدّل قسم من التبويبات وهو كامل
    pg.locator('#tabs button').nth(1).click(); pg.wait_for_timeout(500)
    ok(pg.evaluate("location.hash") != '#' + tid, 'التبويب بيشتغل (غيّر القسم)')
    ok(not errs, 'مفيش أخطاء JS في الشريط: ' + '; '.join(errs)); ctx.close()

    # الشريط في شاشة الكمبيوتر
    ctx, pg, errs = mk(b, w=1280, h=800, mobile=False)
    pg.evaluate(f"location.hash='{tid}'"); pg.wait_for_timeout(800)
    pg.evaluate("""window.__t=[];const bar=document.querySelector('#bar');new MutationObserver(()=>__t.push(bar.classList.contains('cmp'))).observe(bar,{attributes:true,attributeFilter:['class']})""")
    for i in range(10):
        pg.mouse.move(640, 500); pg.mouse.wheel(0, 70); pg.wait_for_timeout(60)
    pg.wait_for_timeout(700)
    ok(len(pg.evaluate('__t')) <= 1, f'كمبيوتر: الشريط مبيرتعشش (اتبدّل {len(pg.evaluate("__t"))})')
    ok(pg.evaluate("getComputedStyle(document.querySelector('#q')).visibility") == 'visible', 'كمبيوتر: خانة البحث فضلت ظاهرة وهو مصغّر')
    ok(not errs, 'كمبيوتر: مفيش أخطاء JS'); ctx.close()

    # ---------- 2) المواعيد ----------
    # الأحد 3 العصر بتوقيت القاهرة
    ctx, pg, errs = mk(b, RANGE, cairo(2026, 11, 29, 15))
    t = hours_text(pg)
    ok('مفتوح دلوقتي' in t and 'السبت - الخميس' in t.replace('–', '-') and '2:30 م' in t and '11:30 م' in t and 'الجمعة | إجازة' in t, 'الأحد 3م: مفتوح + جدول الأيام والساعات + الجمعة إجازة | ' + t)
    ok('بيقفل 11:30 م' in t, 'بيقول هيقفل امتى')
    ok('كل يوم من' not in t, 'الجملة القديمة مبقتش بتظهر')
    ok(pg.evaluate("[...document.querySelectorAll('#hw .hr b')].map(x=>x.textContent).join('|')") == '2:30 م – 11:30 م|إجازة', 'قيمة الساعات متظبطة')
    pg.clock.set_fixed_time(cairo(2026, 11, 29, 12))
    t = hours_text(pg); ok('مقفول دلوقتي' in t and 'بيفتح النهارده 2:30 م' in t, 'الأحد 12 الضهر: مقفول وهيفتح النهارده | ' + t)
    pg.clock.set_fixed_time(cairo(2026, 11, 29, 23, 45))
    t = hours_text(pg); ok('مقفول دلوقتي' in t and 'بيفتح بكرة 2:30 م' in t, 'الأحد 11:45م: مقفول وهيفتح بكرة | ' + t)
    pg.clock.set_fixed_time(cairo(2026, 11, 27, 16))
    t = hours_text(pg); ok('مقفول دلوقتي' in t and 'بيفتح بكرة 2:30 م' in t, 'الجمعة (إجازة): مقفول وهيفتح بكرة السبت | ' + t)
    pg.clock.set_fixed_time(cairo(2026, 11, 26, 23, 45))
    t = hours_text(pg); ok('مقفول دلوقتي' in t and 'بيفتح يوم السبت 2:30 م' in t, 'الخميس 11:45م: الجمعة إجازة فبيفتح يوم السبت | ' + t)
    pg.clock.set_fixed_time(cairo(2026, 11, 26, 14, 29))
    t = hours_text(pg); ok('مقفول دلوقتي' in t, 'قبل الفتح بدقيقة: مقفول')
    pg.clock.set_fixed_time(cairo(2026, 11, 26, 14, 30))
    t = hours_text(pg); ok('مفتوح دلوقتي' in t, 'ساعة الفتح بالظبط: مفتوح')
    pg.clock.set_fixed_time(cairo(2026, 11, 26, 23, 30))
    t = hours_text(pg); ok('مقفول دلوقتي' in t, 'ساعة القفل بالظبط: مقفول')
    ok(not errs, 'مفيش أخطاء JS في المواعيد'); ctx.close()

    # بيقفل بعد نص الليل
    NIGHT = {'cfg': {'hours': {'mode': 'range', 'from': '14:30', 'to': '01:30', 'off': 'الجمعة', 'text': 'x'}}}
    ctx, pg, errs = mk(b, NIGHT, cairo(2026, 11, 29, 0, 30))  # الأحد 12:30 ص = تكملة سهرة السبت
    t = hours_text(pg); ok('مفتوح دلوقتي' in t and 'بيقفل 1:30 ص' in t and 'السبت - الخميس' in t.replace('–', '-'), 'بعد نص الليل (سهرة السبت): مفتوح لحد 1:30 ص | ' + t)
    pg.clock.set_fixed_time(cairo(2026, 11, 28, 0, 30))  # السبت 12:30 ص = تكملة الجمعة (إجازة)
    t = hours_text(pg); ok('مقفول دلوقتي' in t and 'بيفتح النهارده 2:30 م' in t, 'بعد نص الليل (تكملة الجمعة الإجازة): مقفول | ' + t)
    ok(not errs, 'مفيش أخطاء JS (سهرة)'); ctx.close()

    # مفتوح دائمًا
    ctx, pg, errs = mk(b, {'cfg': {'hours': {'mode': 'always', 'off': '', 'text': 'مفتوح دائمًا'}}}, cairo(2026, 11, 29, 3))
    t = hours_text(pg); ok('مفتوح دلوقتي' in t and 'كل يوم' in t and 'طول اليوم' in t and 'بيقفل' not in t, 'مفتوح دائمًا: كل يوم طول اليوم | ' + t); ctx.close()
    ctx, pg, errs = mk(b, {'cfg': {'hours': {'mode': 'always', 'off': 'الجمعة', 'text': 'مفتوح كل يوم ما عدا الجمعة'}}}, cairo(2026, 11, 27, 12))
    t = hours_text(pg); ok('مقفول دلوقتي' in t and 'بيفتح بكرة' in t and 'الجمعة | إجازة' in t, 'دائمًا ما عدا الجمعة: مقفول يوم الجمعة | ' + t); ctx.close()

    # يوم إجازة غير الجمعة → مجموعتين أيام
    ctx, pg, errs = mk(b, {'cfg': {'hours': {'mode': 'range', 'from': '10:00', 'to': '22:00', 'off': 'يوم الاثنين', 'text': 'x'}}}, cairo(2026, 11, 29, 12))
    t = hours_text(pg).replace('–', '-'); ok('السبت و الأحد' in t.replace('  ', ' ') or 'السبت والأحد' in t, 'إجازة الاثنين: السبت والأحد في سطر | ' + t)
    ok('الثلاثاء - الجمعة' in t and 'الاثنين | إجازة' in t, 'والثلاثاء لحد الجمعة في سطر والاثنين إجازة | ' + t); ctx.close()

    # الصيغة القديمة من config.json (من غير بيانات منظّمة)
    ctx, pg, errs = mk(b, {}, cairo(2026, 11, 29, 15), catalog_hours='كل يوم من 2:30 م إلى 11:30 م، الجمعة إجازة')
    t = hours_text(pg); ok('مفتوح دلوقتي' in t and 'الجمعة | إجازة' in t and '2:30 م' in t, 'نص قديم من config: بيتفكّ ويتعرض جدول | ' + t); ctx.close()
    ctx, pg, errs = mk(b, {}, cairo(2026, 11, 29, 15), catalog_hours='من الساعة 2 لحد 11 والجمعة مفيش')
    t = hours_text(pg); ok('من الساعة 2 لحد 11 والجمعة مفيش' in t and 'مفتوح دلوقتي' not in t, 'نص مش مفهوم: بيتعرض زي ما هو من غير تخمين | ' + t); ctx.close()

    # حماية: نص الإجازة ممكن يكون أي حاجة
    ctx, pg, errs = mk(b, {'cfg': {'hours': {'mode': 'range', 'from': '10:00', 'to': '22:00', 'off': '<img src=x onerror=window.__x=1>', 'text': 'x'}}}, cairo(2026, 11, 29, 12))
    t = hours_text(pg)
    ok(pg.evaluate("document.querySelectorAll('#hw img').length") == 0 and pg.evaluate("window.__x") is None, 'نص الإجازة مبيتنفّذش كـ HTML'); ctx.close()

    # الشكل على موبايل صغير وشاشة كمبيوتر: مفيش قص أو سكرول أفقي
    for w, h, mob in [(320, 640, True), (1280, 800, False)]:
        ctx, pg, errs = mk(b, RANGE, cairo(2026, 11, 29, 15), w=w, h=h, mobile=mob)
        hours_text(pg)
        ov = pg.evaluate("(()=>{const c=document.querySelector('#hw').getBoundingClientRect(),bad=[...document.querySelectorAll('#hw *')].filter(e=>{const r=e.getBoundingClientRect();return r.width&&(r.left<c.left-1||r.right>c.right+1)});return bad.length})()")
        ok(ov == 0 and not pg.evaluate("document.documentElement.scrollWidth>innerWidth"), f'{w}px: مفيش عنصر خارج كارت المواعيد ولا سكرول أفقي'); ctx.close()
    b.close()

print('\nFAILS:', len(fails))
for f in fails: print(' -', f)
sys.exit(1 if fails else 0)
