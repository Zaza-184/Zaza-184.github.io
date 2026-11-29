#!/usr/bin/env python3
"""المرحلة 5: شاشة البحث. التشغيل:  python -I tests/test_phase5.py
بيشغّل الموقع على سيرفر مؤقت من نفس الفولدر (محتاج: pip install playwright && playwright install chromium).
مش بيلمس بيانات حقيقية ومش جزء من الموقع المنشور.
لو الموقع في مكان تاني: ZAZA_SITE=/path/to/site python -I tests/test_phase5.py"""
import os, sys, threading, http.server, functools, pathlib, json
from playwright.sync_api import sync_playwright

SITE = pathlib.Path(os.environ.get('ZAZA_SITE') or pathlib.Path(__file__).resolve().parent.parent)
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a, **k): pass


H = functools.partial(Q, directory=str(SITE))
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H)
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{srv.server_address[1]}/index.html'
fails = []


def ok(c, msg):
    print(('ok   ' if c else 'FAIL ') + msg)
    if not c: fails.append(msg)


def nav(pg):
    return pg.evaluate("Object.fromEntries([...document.querySelectorAll('.zb button')].map(b=>[b.dataset.z,b.getAttribute('aria-current')]))")


def fresh(b, w=390, h=844, mobile=True, init=''):
    ctx = b.new_context(viewport={'width': w, 'height': h}, is_mobile=mobile, has_touch=mobile, locale='ar-EG')
    pg = ctx.new_page(); errs = []
    pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.add_init_script("try{sessionStorage.zi=1}catch(e){}" + init)
    pg.goto(URL); pg.wait_for_selector('#home .tile'); pg.wait_for_timeout(300)
    return ctx, pg, errs


def typed(pg, q):
    pg.fill('#qi', ''); pg.fill('#qi', q); pg.wait_for_timeout(150)


with sync_playwright() as p:
    b = p.chromium.launch()

    # ---- 1) الرئيسية → شاشة البحث + تنوير التبويب ----
    ctx, pg, errs = fresh(b)
    n = nav(pg); ok(n['h'] == 'true' and n['q'] == 'false', 'الرئيسية: تبويب «الرئيسية» منوّر و«بحث» لأ')
    ok(pg.evaluate("document.querySelector('#gq').tagName") == 'BUTTON', 'حقل بحث الرئيسية بقى زرار بيفتح الشاشة')
    pg.tap('#gq'); pg.wait_for_timeout(300)
    ok(pg.evaluate('location.hash') == '#search' and not pg.evaluate("document.querySelector('#srch').hidden"), 'ضغطة على حقل الرئيسية بتفتح شاشة البحث')
    n = nav(pg); ok(n['q'] == 'true' and n['h'] == 'false', 'شاشة البحث: تبويب «بحث» هو المنوّر')
    ok(pg.evaluate('document.activeElement.id') == 'qi', 'الحقل واخد الفوكس أول ما الشاشة تفتح')
    ok(pg.evaluate("document.querySelector('#hero').hidden && document.querySelector('#home').hidden"), 'الرئيسية متخفية في شاشة البحث')
    pg.tap('#qback'); pg.wait_for_timeout(200)
    ok(pg.evaluate('location.hash') == '' and nav(pg)['h'] == 'true', 'زرار الرجوع بيرجّع للرئيسية والتبويب بيتنوّر')
    pg.tap('.zb [data-z=q]'); pg.wait_for_timeout(300)
    ok(pg.evaluate('location.hash') == '#search' and nav(pg)['q'] == 'true', 'التبويب السفلي «بحث» بيفتح الشاشة')

    # ---- 2) النتايج + الشريط الثابت ----
    typed(pg, 'assassin')
    items = pg.locator('.q-item')
    ok(items.count() >= 2, f'نتايج «assassin» ظهرت ({items.count()})')
    ok(all('assassin' in t.lower() for t in items.locator('b').all_inner_texts()), 'كل النتايج فيها الكلمة المكتوبة')
    ok(pg.locator('.q-meta mark').count() >= 1, 'الكلمة المطابقة متعلّمة')
    ok(pg.locator('#qchips button').count() >= 2, 'شرايح الأقسام ظهرت')
    ok('نتايج' in pg.inner_text('.q-count') or 'نتيجة' in pg.inner_text('.q-count'), 'سطر عدد النتايج ظاهر')
    pg.mouse.wheel(0, 900); pg.wait_for_timeout(400)
    top = pg.evaluate("document.querySelector('#qbar').getBoundingClientRect().top")
    ok(abs(top) <= 1 and pg.evaluate('scrollY') > 100, f'شريط البحث ثابت فوق مع السكرول (top={top})')
    ok(nav(pg)['q'] == 'true', 'التبويب فاضل منوّر بعد السكرول')
    pg.evaluate('scrollTo(0,0)')

    # ---- 3) تصفية بالقسم ----
    chips = pg.locator('#qchips button')
    first = chips.nth(1); sec = first.get_attribute('data-sf'); first.tap(); pg.wait_for_timeout(200)
    ts = set(pg.locator('.q-item').evaluate_all("els=>els.map(e=>e.dataset.qt)"))
    ok(ts == {sec}, f'شريحة القسم بتصفّي النتايج لقسم {sec} بس')
    ok(first.get_attribute('aria-pressed') == 'true', 'الشريحة المختارة aria-pressed')
    chips.nth(0).tap(); pg.wait_for_timeout(200)

    # ---- 4) فتح لعبة من النتايج + السلة بتاخد القسم الصح + الرجوع لنفس المكان ----
    pg.evaluate('scrollTo(0,300)'); pg.wait_for_timeout(200)
    modded = pg.locator('.q-item[data-qt=modded]').nth(4)  # عنصر ظاهر فعلًا في الشاشة بعد السكرول (الأول ممكن يبقى تحت الشريط الثابت)
    ok(modded.count() == 1, 'فيه نتيجة من PS4 معدّل')
    modded.tap(); pg.wait_for_timeout(500)
    ok(pg.evaluate("!!document.querySelector('#dd[open]')"), 'ضغطة على نتيجة بتفتح نافذة اللعبة')
    ok(pg.evaluate('location.hash') == '#search', 'الهاش فاضل #search (مفيش خروج من الشاشة)')
    pg.tap('#dd .ft .add'); pg.wait_for_timeout(200)
    cart = json.loads(pg.evaluate("localStorage.getItem('zaza_cart')||'[]'"))
    ok(len(cart) == 1 and cart[0]['id'].startswith('modded|'), f'السلة بتسجّل القسم صح من شاشة البحث ({cart[0]["id"] if cart else None})')
    pg.tap('#dd [data-x]'); pg.wait_for_timeout(400)
    ok(not pg.evaluate("!!document.querySelector('#dd[open]')"), 'النافذة اتقفلت')
    ok(pg.evaluate('location.hash') == '#search' and pg.locator('.q-item').count() >= 2, 'بعد القفل لسه في شاشة البحث والنتايج زي ما هي')
    ok(pg.evaluate('document.querySelector("#qi").value') == 'assassin', 'نص البحث متحفظ')
    ok(abs(pg.evaluate('scrollY') - 300) < 40, f'مكان السكرول اتحافظ عليه ({pg.evaluate("scrollY")})')

    # ---- 5) آخر بحث ----
    rec = json.loads(pg.evaluate("localStorage.zaza_recent||'[]'"))
    ok(rec[:1] == ['assassin'], f'البحث اتسجّل في آخر بحث بعد فتح نتيجة {rec}')
    pg.tap('#qx'); pg.wait_for_timeout(200)
    ok(pg.evaluate("document.querySelector('#qi').value") == '' and pg.locator('.q-recent li').count() == 1, 'مسح النص بيعرض «آخر بحث»')
    ok('آخر بحث' in pg.inner_text('#qbody'), 'عنوان «آخر بحث» ظاهر')
    pg.tap('.q-rb'); pg.wait_for_timeout(200)
    ok(pg.evaluate("document.querySelector('#qi').value") == 'assassin' and pg.locator('.q-item').count() >= 2, 'الضغط على بحث قديم بيرجّع نتايجه')
    pg.tap('#qx'); pg.tap('.q-rx'); pg.wait_for_timeout(200)
    ok(pg.locator('.q-recent li').count() == 0 and json.loads(pg.evaluate("localStorage.zaza_recent||'[]'")) == [], 'حذف بحث واحد شغّال')
    # prefix dedupe: الكتابة المتدرّجة متتسجّلش حروف حروف
    pg.fill('#qi', 'ass'); pg.wait_for_timeout(1500)
    pg.fill('#qi', 'assassins'); pg.wait_for_timeout(1500)
    rec = json.loads(pg.evaluate("localStorage.zaza_recent"))
    ok(rec == ['assassins'], f'الكتابة المتدرّجة اتدمجت في بحث واحد {rec}')
    pg.fill('#qi', 'zzqqxx'); pg.keyboard.press('Enter'); pg.wait_for_timeout(1500)
    ok('zzqqxx' not in json.loads(pg.evaluate("localStorage.zaza_recent")), 'بحث من غير نتايج بالكتابة بس مش بيتسجّل')
    pg.evaluate("localStorage.zaza_recent=JSON.stringify(['a1','a2','a3','a4','a5','a6','a7','a8'])")
    typed(pg, 'FIFA'); pg.keyboard.press('Enter'); pg.wait_for_timeout(200)
    r8 = json.loads(pg.evaluate("localStorage.zaza_recent"))
    ok(len(r8) == 8 and r8[0] == 'FIFA', 'آخر بحث بيحتفظ بـ 8 بس والأحدث الأول')
    pg.tap('#qx'); pg.tap('#qclr'); pg.wait_for_timeout(200)
    ok(pg.locator('.q-recent').count() == 0, '«مسح الكل» شغّال')

    # ---- 6) من غير نتيجة ----
    typed(pg, 'zzqqxx')
    ok('مش لاقي' in pg.inner_text('#qbody') and pg.locator('[data-aiq]').count() == 1, 'رسالة «مش لاقي» + زرار اسأل المساعد')
    ok(pg.locator('#qchips').is_hidden(), 'شرايح الأقسام مخفية من غير نتايج')

    # ---- 7) الملحقات ----
    typed(pg, 'دراع')
    acc = pg.locator('.q-item[data-qa]')
    ok(acc.count() >= 1, f'نتايج ملحقات ظهرت ({acc.count()})')
    name = acc.first.get_attribute('data-qk'); acc.first.tap(); pg.wait_for_timeout(500)
    ok(pg.evaluate('location.hash') == '#products' and pg.evaluate("document.querySelector('#q').value") == name, 'ضغطة على ملحق بتفتح القسم والبحث مكتوب فيه اسمه')
    ok(pg.locator('#out article').count() >= 1, 'كارت الملحق ظاهر')
    pg.locator('#out article .ic, #out article .emo').first.tap(); pg.wait_for_timeout(300)
    ok(not errs, f'ضغطة على كارت ملحق بعد البحث مبتكسرش الصفحة {errs[:1]}')
    pg.go_back(); pg.wait_for_timeout(400)
    ok(pg.evaluate('location.hash') == '#search' and pg.locator('.q-item').count() >= 1, 'زرار الرجوع في المتصفح بيرجّع لشاشة البحث بنتايجها')
    ok(nav(pg)['q'] == 'true', 'والتبويب منوّر تاني')

    # ---- 8) تصفّح بالنوع ----
    pg.tap('#qx'); pg.wait_for_timeout(100)
    g = pg.locator('.q-genres button').first; gname = g.inner_text(); g.tap(); pg.wait_for_timeout(300)
    ok(pg.evaluate("document.querySelector('#qi').value") == gname, f'زرار النوع «{gname}» بيبحث بيه')
    ok(not errs, f'مفيش أخطاء جافاسكريبت في السيناريو كله {errs[:2]}'); ctx.close()

    # ---- 9) فتح مباشر لـ #search + نوع من الرئيسية ----
    ctx, pg, errs = fresh(b)
    pg.goto(URL + '#search'); pg.reload(); pg.wait_for_timeout(500)
    ok(not pg.evaluate("document.querySelector('#srch').hidden") and nav(pg)['q'] == 'true', 'فتح #search مباشرة بيشتغل والتبويب منوّر')
    pg.goto(URL.replace('#search', '')); pg.evaluate("location.hash=''"); pg.wait_for_timeout(300)
    pg.locator('#gn [data-gn]').first.tap(); pg.wait_for_timeout(400)
    ok(pg.evaluate('location.hash') == '#search' and pg.locator('.q-item').count() >= 1, 'نوع من الرئيسية بيفتح شاشة البحث بنتايجه')
    ctx.close()

    # ---- 10) أمان: نص ملغّم + التخزين مقفول ----
    ctx, pg, errs = fresh(b)
    pg.tap('.zb [data-z=q]'); pg.wait_for_timeout(200)
    evil = '<img src=x onerror=window.__x=1>"\'&'
    typed(pg, evil); pg.keyboard.press('Enter'); pg.wait_for_timeout(300)
    ok(pg.evaluate('window.__x') is None and pg.locator('#qbody img[src=x]').count() == 0, 'نص ملغّم متنفّذش (متهرّب صح)')
    pg.tap('#qx'); pg.wait_for_timeout(100)
    ok(pg.evaluate('window.__x') is None, 'آخر بحث بيهرّب النص برضه')
    ctx.close()
    ctx, pg, errs = fresh(b, init="Object.defineProperty(window,'localStorage',{get(){throw new Error('blocked')}});")
    pg.tap('.zb [data-z=q]'); pg.wait_for_timeout(200); typed(pg, 'FIFA'); pg.keyboard.press('Enter'); pg.wait_for_timeout(300)
    ok(pg.locator('.q-item').count() >= 1 and not [e for e in errs if 'blocked' in e], 'البحث شغّال حتى لو تخزين المتصفح مقفول')
    ctx.close()

    # ---- 11) كمبيوتر ----
    ctx, pg, errs = fresh(b, 1280, 800, False)
    pg.click('.zb [data-z=q]'); pg.wait_for_timeout(300); typed(pg, 'call of duty')
    cols = pg.evaluate("getComputedStyle(document.querySelector('.q-list')).gridTemplateColumns.split(' ').length")
    ok(cols == 3, f'على الكمبيوتر النتايج 3 أعمدة ({cols})')
    ok(pg.evaluate("document.querySelector('#qbar').getBoundingClientRect().width") <= 1241, 'عرض الشريط محدود على الشاشة الكبيرة')
    ok(not errs, f'مفيش أخطاء على الكمبيوتر {errs[:1]}'); ctx.close()
    b.close()

srv.shutdown()
print('\n' + ('كل الاختبارات نجحت ✔' if not fails else f'فشل {len(fails)}: ' + ' | '.join(fails)))
sys.exit(1 if fails else 0)
