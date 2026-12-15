// Paste into DevTools console on any https://www.airalo.com page. Downloads a CSV of all packages.
(async () => {
  const H = { headers: { accept: 'application/json' } }, sleep = ms => new Promise(r => setTimeout(r, ms));
  const q = v => { v = v == null ? '' : String(v); return /[",\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; };
  const cs = await (await fetch('/api/v4/countries', H)).json(), rs = await (await fetch('/api/v4/regions', H)).json();
  const jobs = [...cs.map(c => ['country', `/api/v4/countries/${c.slug}`]), ...rs.map(r => ['region', `/api/v4/regions/${r.slug}`]), ['global', '/api/v4/regions/world']];
  const out = ['scope,location_slug,location,countries_covered,package_id,package_slug,title,data,data_mb,is_unlimited,days,voice_min,sms,price,currency,operator,plan_type,operator_type,package_type,in_stock,networks'];
  for (const [i, [scope, u]] of jobs.entries()) {
    for (let a = 0; a < 3; a++) {
      try {
        const r = await fetch(u, H);
        if (r.status === 429) { await sleep(5000); continue; }
        if (!r.ok) break;
        const d = await r.json();
        for (const p of d.packages || []) {
          const o = p.operator || {};
          out.push([scope, d.slug, d.title_en || d.title, (o.countries || []).length || (scope === 'country' ? 1 : ''), p.id, p.slug, p.title_en || p.title, p.data_en || p.data, p.amount, p.is_unlimited ? 1 : 0, p.day, p.voice ?? '', p.text ?? '', p.price?.amount, p.price?.currency?.code, o.title, o.plan_type, o.type, p.type, p.is_stock ? 1 : 0, (o.networks || []).map(n => n.network + ' ' + n.service_type).join('; ')].map(q).join(','));
        }
        break;
      } catch (e) { await sleep(2000); }
    }
    console.log(`${i + 1}/${jobs.length}`); await sleep(350);
  }
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([out.join('\n')], { type: 'text/csv' }));
  a.download = `airalo-prices-${new Date().toISOString().slice(0, 10)}.csv`; a.click();
  console.log(`${out.length - 1} packages`);
})();
