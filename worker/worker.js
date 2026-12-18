/* ZAZA AI worker (Cloudflare Workers AI). بيستقبل سؤال الزبون من الموقع ويرد بنص قصير + أرقام ألعاب من المرشحين بس.
   اللي ممنوع عليه: يخترع سعر أو ضمان أو دفع أو مواعيد. لو الرد مخالف، بنرفضه والموقع بيرجع للمساعد العادي. */
const ORIGINS = ['https://zaza-184.github.io'];      // لو عندك دومين خاص ضيفه هنا
const MODEL = '@cf/google/gemma-4-26b-a4b-it';
const GROUND = ['ضمان','استرجاع','ترجيع','توصيل','شحن','فودافون','انستا','دفع','مواعيد','ساعات العمل','ساعات الشغل','عنوان','فروع','فرعنا','تقسيط','خصم','عروض','تخفيض'];
const AR = '\\u0621-\\u064a';
const mention = (txt, w) => new RegExp('(^|[^' + AR + '])(ال|وال|بال|لل|و|ب|ل|ف)?' + w).test(txt);
const SYS = `أنت "مساعد ZAZA" في متجر ألعاب بلايستيشن مصري. بتتكلم بالعامية المصرية بأسلوب ودود ومختصر (جملتين أو تلاتة).
القواعد:
1) اختار الألعاب من قايمة المرشحين (cands) بس وارجع أرقامها (i) في picks. ممنوع تقول إن عندنا لعبة مش في القايمة.
2) ممنوع تذكر أي سعر أو رقم أو ضمان أو توصيل أو دفع أو مواعيد أو عنوان إلا لو مكتوب حرفيًا في facts. لو السؤال محتاج معلومة مش مكتوبة، خلّي need_wa=true وقول إننا هنأكدها معاه على واتساب.
3) الجهاز (plat): لو PS5 فأكونتات PS4 بتشتغل عليه، لكن المعدّل لأ. لو PS4 فأكونتات PS5 مش هتشتغل. المرشح اللي on=0 مش مناسب لجهازه، واللي ok=0 نافد، ماتقترحهمش.
4) ماتخترعش معلومات عن اللعبة غير اللي في tags و t و ar.
5) رد JSON بس بالشكل: {"reply":"...","picks":[أرقام],"need_wa":false} من غير markdown ومن غير أي كلام خارج الـJSON.`;
const J = (o, s, h) => new Response(JSON.stringify(o), { status: s || 200, headers: { 'Content-Type': 'application/json; charset=utf-8', ...h } });
export default {
  async fetch(req, env) {
    if (req.method === 'GET' && new URL(req.url).pathname === '/health') return J({ ok: true, ai_binding: !!(env && env.AI), model: MODEL }, 200, { 'Access-Control-Allow-Origin': '*' });
    const origin = req.headers.get('Origin') || '';
    const ok = ORIGINS.includes(origin) || (env.DEV === '1' && origin.startsWith('http://localhost'));
    const cors = { 'Access-Control-Allow-Origin': ok ? origin : 'null', 'Vary': 'Origin', 'Access-Control-Allow-Methods': 'POST, OPTIONS', 'Access-Control-Allow-Headers': 'Content-Type' };
    if (req.method === 'OPTIONS') return new Response(null, { status: ok ? 204 : 403, headers: cors });
    if (req.method !== 'POST' || !ok) return J({ error: 'forbidden' }, 403, cors);
    let b;
    try { const raw = await req.text(); if (raw.length > 14000) throw 0; b = JSON.parse(raw); } catch { return J({ error: 'bad_request' }, 400, cors); }
    const q = String(b.q || '').trim().slice(0, 300);
    if (!q) return J({ error: 'bad_request' }, 400, cors);
    const cands = (Array.isArray(b.cands) ? b.cands : []).slice(0, 14).map((c, i) => ({ i, t: String(c.t || '').slice(0, 80), ar: String(c.ar || '').slice(0, 60), tags: (c.tags || []).slice(0, 8).map(String), on: c.on ? 1 : 0, ok: c.ok ? 1 : 0, tabs: (c.tabs || []).slice(0, 4).map(String) }));
    const hist = (Array.isArray(b.hist) ? b.hist : []).slice(-6).map(h => ({ r: h.r === 'a' ? 'a' : 'u', t: String(h.t || '').slice(0, 200) }));
    const facts = { about: b.facts && b.facts.about || {}, faq: ((b.facts && b.facts.faq) || []).slice(0, 12).map(f => ({ q: String(f.q || '').slice(0, 120), a: String(f.a || '').slice(0, 300) })) };
    const plat = b.plat === 'PS5' ? 'PS5' : b.plat === 'PS4' ? 'PS4' : '';
    const factsStr = JSON.stringify(facts);
    let out;
    try {
      const r = await env.AI.run(MODEL, { messages: [{ role: 'system', content: SYS }, { role: 'user', content: JSON.stringify({ q, plat, hist, cands, facts }) }], max_completion_tokens: 600, temperature: 0.3, chat_template_kwargs: { enable_thinking: false } });
      out = (r && (r.choices && r.choices[0] && r.choices[0].message && r.choices[0].message.content)) || (r && (r.response || (r.result && r.result.response))) || '';
    } catch { return J({ error: 'ai_unavailable' }, 503, cors); }
    let j;
    try { const s = String(out); j = JSON.parse(s.slice(s.indexOf('{'), s.lastIndexOf('}') + 1)); } catch { return J({ error: 'bad_output' }, 422, cors); }
    let reply = String(j.reply || '').replace(/[*#`_>]/g, '').trim();
    if (!reply || reply.length > 500) return J({ error: 'bad_output' }, 422, cors);
    // حراسة 1: أي رقم من خانتين أو أكتر (سعر) غير أسماء المرشحين مرفوض
    let chk = reply;
    cands.forEach(c => { if (c.t) chk = chk.split(c.t).join(' '); if (c.ar) chk = chk.split(c.ar).join(' '); });
    chk = chk.replace(/ps ?[45]/gi, ' ').replace(/[٠-٩]/g, d => '٠١٢٣٤٥٦٧٨٩'.indexOf(d));
    const known = new Set((cands.map(c => c.t + ' ' + c.ar).join(' ') + ' ' + factsStr).replace(/[٠-٩]/g, d => '٠١٢٣٤٥٦٧٨٩'.indexOf(d)).match(/\d{2,}/g) || []);
    if ((chk.match(/\d{2,}/g) || []).some(n => !known.has(n))) return J({ error: 'ungrounded' }, 422, cors);
    // حراسة 2: كلام عن ضمان/دفع/مواعيد... لازم يكون مكتوب في معلومات المتجر
    const A = facts.about || {};
    const backed = w => factsStr.includes(w) || (/^(عنوان|فروع|فرعنا)$/.test(w) && A.address) || (/^(مواعيد|ساعات العمل|ساعات الشغل)$/.test(w) && A.hours);
    if (GROUND.some(w => mention(reply, w) && !backed(w))) return J({ error: 'ungrounded' }, 422, cors);
    const picks = [...new Set((Array.isArray(j.picks) ? j.picks : []).map(Number))].filter(i => Number.isInteger(i) && cands[i] && cands[i].on && cands[i].ok).slice(0, 4);
    return J({ reply, picks, need_wa: !!j.need_wa }, 200, cors);
  }
};
