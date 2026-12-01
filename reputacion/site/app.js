{
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[c]));
const nf = (d) => new Intl.NumberFormat('es-AR', {minimumFractionDigits: d, maximumFractionDigits: d});
const F = {
  int: (v) => nf(0).format(v),
  num1: (v) => nf(1).format(v), num2: (v) => nf(2).format(v), num3: (v) => nf(3).format(v),
  pct1: (v) => nf(1).format(v) + ' %', pct2: (v) => nf(2).format(v) + ' %',
  x2: (v) => nf(2).format(v) + '×',
  p: (v) => (v < 0.001 ? 'p < 0,001' : 'p = ' + nf(v < 0.01 ? 3 : 2).format(v)),
  k: (v) => (v >= 1e6 ? nf(1).format(v / 1e6) + ' M' : v >= 1e4 ? nf(1).format(v / 1e3) + ' k' : nf(0).format(v)),
  raw: (v) => v,
};
const fmt = (v, f = 'raw') => (v === null || v === undefined || Number.isNaN(v) ? '—' : F[f](v));
const fecha = (s) => { const [y, m, d] = s.split('-'); return `${d}/${m}/${y.slice(2)}`; };
const MES = ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'];
const mesTxt = (s) => { const [y, m] = s.split('-'); return `${MES[+m - 1]} ${y}`; };
const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const tip = $('#tip');
function showTip(ev, html) {
  tip.innerHTML = html; tip.hidden = false;
  const r = tip.getBoundingClientRect();
  let x = ev.pageX + 14, y = ev.pageY + 14;
  if (x + r.width > window.scrollX + document.documentElement.clientWidth - 8) x = ev.pageX - r.width - 14;
  if (x < 8) x = 8;
  tip.style.left = x + 'px'; tip.style.top = y + 'px';
}
const hideTip = () => { tip.hidden = true; };

fetch('data.json').then((r) => r.json()).then(init).catch((e) => {
  document.body.insertAdjacentHTML('afterbegin', `<p style="padding:20px;color:#d90429">No se pudieron cargar los datos (${esc(e.message)}).</p>`);
});

function init(D) {
  const R = D.resumen;
  const SEG = Object.fromEntries(D.segmentos.map((s) => [s.clave, s]));
  const calSos = D.calidad.find((c) => c.indicador.startsWith('Sospechosa'));
  const ctx = {resumen: R, seg: SEG, generado: D.generado};
  const get = (path) => path.split('.').reduce((o, k) => (o == null ? o : o[k]), ctx);

  // ------------------------------------------------ textos enlazados a datos
  $$('[data-k]').forEach((el) => { el.textContent = fmt(get(el.dataset.k), el.dataset.f || 'raw'); });

  // ------------------------------------------------ KPIs
  const kpis = [
    {l: 'Textos analizados', v: F.int(R.textos_validos), d: 'comentarios y tweets'},
    {l: 'Positivos en su Instagram', v: F.pct1(SEG.ig_propio.pct_pos), d: `IC ${F.num1(SEG.ig_propio.ic_pos_lo)}–${F.num1(SEG.ig_propio.ic_pos_hi)} %`, c: '#2fd98a'},
    {l: 'Negativos en su Instagram', v: F.pct1(SEG.ig_propio.pct_neg), d: `IC ${F.num1(SEG.ig_propio.ic_neg_lo)}–${F.num1(SEG.ig_propio.ic_neg_hi)} %`, c: '#ff4d5e'},
    {l: 'Seguidores (IG + FB + X)', v: F.k(R.seguidores_total), d: `${F.int(D.plataformas[0].seguidores)} en Instagram`},
    {l: 'Engagement mediano', v: F.pct2(R.er_mediana), d: `${R.posts_propios_analizados} posts · SocialBlade ${R.grado_socialblade}`},
    {l: 'Cuentas sospechosas', v: F.pct1(calSos.pct), d: `muestra de ${calSos.muestra} comentaristas`},
  ];
  $('#kpis').innerHTML = kpis.map((k) => `<div class="kpi"><div class="l">${esc(k.l)}</div><div class="v"${k.c ? ` style="color:${k.c}"` : ''}>${esc(k.v)}</div><div class="d">${esc(k.d)}</div></div>`).join('');

  // ------------------------------------------------ traza principal
  const hitoBox = $('#hitoBox');
  const hitoHTML = (h) => `<span class="flag-mini ${h.bandera}" style="width:18px;height:13px;margin-top:5px;flex:none"></span><div><div class="t">${esc(h.titulo)} · ${fecha(h.fecha)}</div><div>${esc(h.detalle)} <a href="${esc(h.url)}" target="_blank" rel="noopener">${esc(h.fuente)} ↗</a></div></div>`;
  let hitoSel = D.hitos[D.hitos.length - 1];
  hitoBox.innerHTML = hitoHTML(hitoSel);
  const parseM = (s) => new Date(Date.UTC(+s.slice(0, 4), +s.slice(5, 7) - 1, 15));
  const parseD = (s) => new Date(Date.UTC(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8, 10)));
  const mens = D.mensual.filter((m) => m.suficiente);
  const xm = D.x_mensual.filter((m) => m.mes >= '2025-01');
  const drawTrace = () => {
    const el = $('#trace'); const W = el.clientWidth, H = el.clientHeight;
    const m = {t: 34, r: 14, b: 96, l: 40};
    const x = d3.scaleUtc([Date.UTC(2025, 0, 1), Date.UTC(2026, 11, 1)], [m.l, W - m.r]);
    const y = d3.scaleLinear([0, 100], [H - m.b, m.t]);
    const yb = d3.scaleLinear([0, d3.max(xm, (d) => d.tweets)], [0, 30]);
    const svg = d3.select(el).html('').append('svg').attr('viewBox', `0 0 ${W} ${H}`);
    const narrow = W < 560;
    svg.append('g').attr('class', 'grid').selectAll('line').data([0, 25, 50, 75, 100]).join('line')
      .attr('x1', m.l).attr('x2', W - m.r).attr('y1', y).attr('y2', y).attr('stroke', '#fff');
    svg.append('g').attr('class', 'axis').attr('transform', `translate(${m.l},0)`)
      .call(d3.axisLeft(y).tickValues([0, 25, 50, 75, 100]).tickFormat((d) => d + '%').tickSize(0)).call((g) => g.select('.domain').remove());
    const ticks = x.ticks(d3.utcMonth.every(narrow ? 6 : 3));
    svg.append('g').attr('class', 'axis').attr('transform', `translate(0,${H - m.b + 10})`)
      .call(d3.axisBottom(x).tickValues(ticks).tickFormat((d) => `${MES[d.getUTCMonth()]} ${String(d.getUTCFullYear()).slice(2)}`).tickSize(0)).call((g) => g.select('.domain').remove());
    // volumen de X (franja inferior)
    const by = H - 6;
    svg.append('g').selectAll('rect').data(xm).join('rect')
      .attr('x', (d) => x(parseM(d.mes)) - 5).attr('width', 10).attr('y', (d) => by - yb(d.tweets)).attr('height', (d) => yb(d.tweets))
      .attr('fill', '#6b737c').attr('rx', 1.5)
      .on('mousemove', (ev, d) => showTip(ev, `<b>${mesTxt(d.mes)}</b><div class="r"><span>Menciones en X</span><span>${F.int(d.tweets)}</span></div>`)).on('mouseleave', hideTip);
    svg.append('text').attr('x', m.l).attr('y', H - 46).attr('fill', '#9ea6ae').attr('font-size', 12).attr('stroke', '#1a1d21').attr('stroke-width', 3).text('Volumen de menciones en X');
    const series = [{k: 'pct_pos', lo: 'pos_lo', hi: 'pos_hi', c: '#2fd98a'}, {k: 'pct_neg', lo: 'neg_lo', hi: 'neg_hi', c: '#ff4d5e'}];
    series.forEach((s) => {
      svg.append('path').datum(mens).attr('fill', s.c).attr('opacity', 0.14)
        .attr('d', d3.area().x((d) => x(parseM(d.mes))).y0((d) => y(d[s.lo])).y1((d) => y(d[s.hi])));
      const p = svg.append('path').datum(mens).attr('fill', 'none').attr('stroke', s.c).attr('stroke-width', 3).attr('stroke-linejoin', 'round')
        .attr('d', d3.line().x((d) => x(parseM(d.mes))).y((d) => y(d[s.k])));
      if (window.matchMedia('(prefers-reduced-motion: no-preference)').matches && !drawTrace.done) {
        const L = p.node().getTotalLength();
        p.attr('stroke-dasharray', `${L} ${L}`).attr('stroke-dashoffset', L).transition().duration(1400).ease(d3.easeCubicOut).attr('stroke-dashoffset', 0);
      }
      svg.append('g').selectAll('circle').data(mens).join('circle').attr('cx', (d) => x(parseM(d.mes))).attr('cy', (d) => y(d[s.k])).attr('r', 3.5).attr('fill', s.c);
    });
    const last = mens[mens.length - 1];
    if (!narrow) {
      svg.append('text').attr('x', x(parseM(last.mes)) + 6).attr('y', y(last.pct_pos) - 8).attr('text-anchor', 'end').attr('fill', '#2fd98a').attr('font-weight', 600).attr('font-size', 13).attr('stroke', '#1a1d21').attr('stroke-width', 4).text('Positivos');
      svg.append('text').attr('x', x(parseM(last.mes)) + 6).attr('y', y(last.pct_neg) - 8).attr('text-anchor', 'end').attr('fill', '#ff4d5e').attr('font-weight', 600).attr('font-size', 13).attr('stroke', '#1a1d21').attr('stroke-width', 4).text('Negativos');
    }
    // zonas de hover por mes
    const bw = (x(Date.UTC(2025, 1, 1)) - x(Date.UTC(2025, 0, 1)));
    const guide = svg.append('line').attr('y1', m.t).attr('y2', H - m.b).attr('stroke', '#fff').attr('opacity', 0);
    svg.append('g').selectAll('rect').data(mens).join('rect')
      .attr('x', (d) => x(parseM(d.mes)) - bw / 2).attr('width', bw).attr('y', m.t).attr('height', H - m.b - m.t).attr('fill', 'transparent')
      .on('mousemove', (ev, d) => { guide.attr('x1', x(parseM(d.mes))).attr('x2', x(parseM(d.mes))).attr('opacity', 0.35);
        showTip(ev, `<b>${mesTxt(d.mes)}</b><div class="r"><span>Positivos</span><span>${F.pct1(d.pct_pos)}</span></div><div class="r"><span>Negativos</span><span>${F.pct1(d.pct_neg)}</span></div><div class="r"><span>Posts · comentarios</span><span>${d.posts} · ${F.int(d.comentarios)}</span></div>`); })
      .on('mouseleave', () => { guide.attr('opacity', 0); hideTip(); });
    // banderas
    const colores = {verde: '#22c47a', amarilla: '#ffd60a', roja: '#ff3b4e'};
    const fl = svg.append('g').selectAll('g').data(D.hitos).join('g').attr('class', 'hito').style('cursor', 'pointer')
      .attr('transform', (d) => `translate(${x(parseD(d.fecha))},0)`)
      .on('click', (ev, d) => { hitoSel = d; hitoBox.innerHTML = hitoHTML(d); drawTrace(); })
      .on('mousemove', (ev, d) => showTip(ev, `<b>${esc(d.titulo)}</b><div>${fecha(d.fecha)}</div>`)).on('mouseleave', hideTip);
    fl.append('line').attr('y1', m.t - 22).attr('y2', H - m.b).attr('stroke', '#e8eaec').attr('stroke-width', 1).attr('opacity', (d) => (d === hitoSel ? 0.7 : 0.22)).attr('stroke-dasharray', '2 3');
    fl.append('rect').attr('x', 0).attr('y', m.t - 24).attr('width', 15).attr('height', 11).attr('rx', 1)
      .attr('fill', (d) => colores[d.bandera] || '#fff').attr('stroke', (d) => (d === hitoSel ? '#ffd60a' : '#0b0c0e')).attr('stroke-width', (d) => (d === hitoSel ? 2 : 1));
    fl.filter((d) => d.bandera === 'negra-blanca').append('path').attr('d', `M0 ${m.t - 13} L15 ${m.t - 24} L15 ${m.t - 13} Z`).attr('fill', '#000');
    fl.filter((d) => d.bandera === 'cuadros').each(function () {
      const g = d3.select(this);
      for (let i = 0; i < 4; i++) for (let j = 0; j < 3; j++) if ((i + j) % 2) g.append('rect').attr('x', i * 3.75).attr('y', m.t - 24 + j * 3.67).attr('width', 3.75).attr('height', 3.67).attr('fill', '#000');
    });
    fl.append('rect').attr('x', -10).attr('y', m.t - 30).attr('width', 32).attr('height', 24).attr('fill', 'transparent');
    drawTrace.done = true;
  };
  new ResizeObserver(drawTrace).observe($('#trace'));

  // ------------------------------------------------ segmentos
  const orden = D.segmentos.map((s) => s.clave);
  $('#segBars').innerHTML = orden.map((k) => {
    const s = SEG[k];
    const pos = s.pct_pos, neg = s.pct_neg, neu = Math.max(0, 100 - pos - neg);
    return `<div><div class="sb-top"><span>${esc(s.segmento)}</span><span class="n">${F.int(s.unidades)} ${esc(s.unidad)} · ${F.int(s.textos)} textos</span></div>
      <div class="sb-bar" aria-label="${esc(s.segmento)}: ${F.pct1(pos)} positivos, ${F.pct1(neg)} negativos">
        <div class="p" style="width:${pos}%"><span>${F.pct1(pos)}</span></div><div class="z" style="width:${neu}%"><span>${F.pct1(neu)}</span></div><div class="n" style="width:${neg}%"><span>${F.pct1(neg)}</span></div></div>
      <div class="sb-ci"><i class="p" style="left:${s.ic_pos_lo}%;width:${s.ic_pos_hi - s.ic_pos_lo}%"></i><i class="n" style="left:${100 - s.ic_neg_hi}%;width:${s.ic_neg_hi - s.ic_neg_lo}%"></i></div></div>`;
  }).join('');
  const vsIg = [['fb_propio', 'Facebook propio'], ['ig_terceros', 'ACTC/APAT'], ['x', 'X'], ['ig_medios', 'IG de medios'], ['youtube', 'YouTube'], ['tiktok', 'TikTok']]
    .filter(([k]) => R['or_neg_' + k + '_vs_ig'] != null)
    .map(([k, n]) => `${n} ${F.x2(R['or_neg_' + k + '_vs_ig'])} (${F.p(R['p_' + k + '_vs_ig'])})`).join(' · ');
  $('#segNote').innerHTML = `Verde: positivos · gris: neutros · rojo: negativos. En cuentas y videos es el promedio por publicación; en X, la proporción de tweets. Chances de un comentario negativo frente a su Instagram: ${vsIg}.`;
  // ------------------------------------------------ sesgo de visibilidad
  const visRows = [
    {l: 'Comentarios de esta semana en sus cuentas (29/11–1/12)', v: R.vis_hoy_neg, lo: R.vis_hoy_lo, hi: R.vis_hoy_hi, d: `${F.int(R.vis_hoy_n)} comentarios`},
    {l: 'Los posts más comentados (10 % superior)', v: R.vis_top_neg, d: `${R.vis_top_posts} publicaciones`},
    {l: 'Conteo crudo de todo lo descargado', v: R.vis_crudo_neg, d: 'sin corregir por publicación'},
    {l: 'Medición: promedio por publicación en Instagram', v: SEG.ig_propio.pct_neg, lo: SEG.ig_propio.ic_neg_lo, hi: SEG.ig_propio.ic_neg_hi, d: `${SEG.ig_propio.unidades} publicaciones`, me: true},
  ];
  const vmax = d3.max(visRows, (r) => r.hi || r.v) * 1.05;
  $('#visBars').innerHTML = visRows.map((r) => `<div class="hb${r.me ? ' me' : ''}"><span class="lab">${esc(r.l)}<br><small style="opacity:.7">${esc(r.d)}</small></span><span class="tr"><i style="width:${(100 * r.v) / vmax}%"></i>${r.lo != null ? `<span class="ci" style="left:${(100 * r.lo) / vmax}%;width:${(100 * (r.hi - r.lo)) / vmax}%"></span>` : ''}</span><span class="val">${F.pct1(r.v)}</span></div>`).join('');
  $('#visNote').textContent = `Lo más visible y lo más reciente es lo más negativo. En el resto de sus publicaciones el promedio de negativos es ${F.pct1(R.vis_resto_neg)}.`;
  const visStats = [
    {v: F.num1(R.vis_ratio_likes) + '×', l: `más likes recibe un comentario negativo que uno positivo (${F.num2(R.vis_likes_neg)} contra ${F.num2(R.vis_likes_pos)}; ${F.p(R.vis_p_likes)}). Las redes los muestran primero.`},
    {v: F.pct1(R.vis_pct_like_neg), l: `de los comentarios negativos tiene al menos un like, contra ${F.pct1(R.vis_pct_like_pos)} de los positivos.`},
    {v: `${R.vis_largo_neg} vs ${R.vis_largo_pos}`, l: `caracteres (mediana): la crítica es más larga y se recuerda más (${F.p(R.vis_p_largo)}).`},
    {v: F.pct1(R.vis_pct_pos_cortos), l: 'de los comentarios positivos tiene 25 caracteres o menos: "Vamos Juli 🔥", que se lee de pasada.'},
  ];
  $('#visStats').innerHTML = visStats.map((s) => `<div class="mini"><div class="v">${esc(s.v)}</div><div class="l">${esc(s.l)}</div></div>`).join('');

  // ------------------------------------------------ motivos
  let grupo = 'comunidad', motSel = null;
  const drawMot = () => {
    const rows = D.motivos.filter((m) => m.grupo === grupo);
    ['pos', 'neg'].forEach((s) => {
      const d = rows.filter((r) => r.sentimiento === s).sort((a, b) => b.n - a.n);
      const max = d3.max(d, (r) => r.ic_hi) || 1;
      $(s === 'pos' ? '#motPos' : '#motNeg').innerHTML = d.map((r) => `<button class="mot${motSel === r.motivo + s ? ' on' : ''}" data-m="${esc(r.motivo)}" data-s="${s}">
        <span class="lab">${esc(r.etiqueta)}</span><span class="tr"><i style="width:${(100 * r.pct) / max}%;background:var(--${s})"></i></span><span class="val">${F.pct1(r.pct)}</span></button>`).join('');
    });
    $$('.mot').forEach((b) => b.addEventListener('click', () => { motSel = b.dataset.m + b.dataset.s; drawMot(); showQuotes(b.dataset.m, b.dataset.s); }));
  };
  const showQuotes = (m, s) => {
    const r = D.motivos.find((x) => x.grupo === grupo && x.motivo === m && x.sentimiento === s);
    if (!r) { $('#motQuotes').innerHTML = ''; return; }
    const ej = [r.ejemplo_1, r.ejemplo_2, r.ejemplo_3].filter(Boolean);
    $('#motQuotes').innerHTML = ej.map((t) => `<blockquote class="q ${s}">“${esc(t)}”<small>${esc(r.etiqueta)} · ${F.int(r.n)} comentarios (${F.pct1(r.pct)} de los ${s === 'pos' ? 'positivos' : 'negativos'})</small></blockquote>`).join('');
  };
  $$('#motivos .seg-ctl button').forEach((b) => b.addEventListener('click', () => {
    $$('#motivos .seg-ctl button').forEach((x) => x.classList.toggle('on', x === b)); grupo = b.dataset.grupo; motSel = null; drawMot();
    const top = D.motivos.filter((m) => m.grupo === grupo && m.sentimiento === 'neg').sort((a, b) => b.n - a.n)[0];
    if (top) { motSel = top.motivo + 'neg'; drawMot(); showQuotes(top.motivo, 'neg'); }
  }));
  { const top = D.motivos.filter((m) => m.grupo === grupo && m.sentimiento === 'neg').sort((a, b) => b.n - a.n)[0]; motSel = top.motivo + 'neg'; drawMot(); showQuotes(top.motivo, 'neg'); }

  // ------------------------------------------------ momentos
  const conv = D.conversaciones.slice().sort((a, b) => (a.post_fecha < b.post_fecha ? -1 : 1));
  const drawMom = () => {
    const el = $('#momentosFig'); const W = el.clientWidth;
    const rowH = 19, top = 34;
    el.style.height = top + conv.length * rowH + 10 + 'px';
    const H = el.clientHeight;
    const lab = W < 560 ? 92 : 132;
    const cx = lab + (W - lab) / 2;
    const half = (W - lab) / 2 - 36;
    const s = d3.scaleLinear([0, 100], [0, half]);
    const svg = d3.select(el).html('').append('svg').attr('viewBox', `0 0 ${W} ${H}`);
    const ink = css('--ink') || '#121416', mute = css('--mute') || '#5b626a', pos = css('--pos') || '#0f9d58', neg = css('--neg') || '#d90429';
    svg.append('text').attr('x', cx - 8).attr('y', 14).attr('text-anchor', 'end').attr('fill', neg).attr('font-size', 13).attr('font-weight', 600).text('← % negativos');
    svg.append('text').attr('x', cx + 8).attr('y', 14).attr('fill', pos).attr('font-size', 13).attr('font-weight', 600).text('% positivos →');
    svg.append('line').attr('x1', cx).attr('x2', cx).attr('y1', top - 8).attr('y2', H - 6).attr('stroke', ink).attr('opacity', 0.3);
    const g = svg.append('g').selectAll('g').data(conv).join('g').attr('transform', (d, i) => `translate(0,${top + i * rowH})`)
      .on('mousemove', (ev, d) => showTip(ev, `<b>${fecha(d.post_fecha)} · ${esc(d.plataforma)} @${esc(d.cuenta)}</b><div>“${esc(d.texto)}”</div><div class="r"><span>Positivos</span><span>${F.pct1(d.p_pos)}</span></div><div class="r"><span>Negativos</span><span>${F.pct1(d.p_neg)}</span></div><div class="r"><span>Comentarios clasificados</span><span>${d.n}</span></div>`))
      .on('mouseleave', hideTip).style('cursor', 'default');
    g.append('rect').attr('x', 0).attr('width', W).attr('height', rowH).attr('fill', 'transparent');
    g.append('text').attr('x', 0).attr('y', 13).attr('fill', mute).attr('font-size', 13).attr('stroke', 'none')
      .text((d) => `${fecha(d.post_fecha)} ${d.plataforma === 'Facebook' ? 'FB' : 'IG'}${d.seg === 'ig_terceros' ? ' ' + (d.cuenta === 'apat_tn' ? 'APAT' : 'ACTC') : ''}`);
    g.append('rect').attr('x', (d) => cx - s(d.p_neg)).attr('y', 3).attr('height', rowH - 6).attr('width', (d) => s(d.p_neg)).attr('fill', neg).attr('rx', 2);
    g.append('rect').attr('x', cx).attr('y', 3).attr('height', rowH - 6).attr('width', (d) => s(d.p_pos)).attr('fill', pos).attr('rx', 2);
    g.append('text').attr('x', (d) => cx - s(d.p_neg) - 4).attr('y', 13).attr('text-anchor', 'end').attr('font-size', 12).attr('fill', mute).attr('stroke', 'none').text((d) => Math.round(d.p_neg));
    g.append('text').attr('x', (d) => cx + s(d.p_pos) + 4).attr('y', 13).attr('font-size', 12).attr('fill', mute).attr('stroke', 'none').text((d) => Math.round(d.p_pos));
  };
  new ResizeObserver(drawMom).observe($('#momentosFig'));

  // ------------------------------------------------ comunidad
  $('#plataformas').innerHTML = D.plataformas.map((p) => `<div class="pcard${p.estado.startsWith('Protegida') ? ' lock' : ''}"><span class="red">${esc(p.red)} <span class="e">${esc(p.cuenta)}</span></span><span class="v">${F.int(p.seguidores)}</span><span class="e">seguidores · ${esc(p.estado)}${p.publicaciones_periodo ? ` · ${F.int(p.publicaciones_periodo)} posts en el período` : ''}</span></div>`).join('');
  const bmax = d3.max(D.benchmark, (b) => b.er_mediana);
  $('#bench').innerHTML = D.benchmark.map((b) => `<div class="hb${b.es_santero ? ' me' : ''}"><span class="lab">${esc(b.piloto)}</span><span class="tr"><i style="width:${(100 * b.er_mediana) / bmax}%"></i></span><span class="val">${F.pct2(b.er_mediana)}</span></div>`).join('') +
    `<p class="note">Seguidores: ${D.benchmark.map((b) => `${esc(b.piloto.split(' ').pop())} ${F.k(b.seguidores)}`).join(' · ')}.</p>`;
  const drawQ = () => {
    const el = $('#trimestres'); const W = el.clientWidth, H = el.clientHeight;
    const m = {t: 22, r: 6, b: 26, l: 6};
    const q = D.trimestres;
    const x = d3.scaleBand(q.map((d) => d.trimestre), [m.l, W - m.r]).padding(0.28);
    const y = d3.scaleLinear([0, d3.max(q, (d) => d.er_mediana) * 1.15], [H - m.b, m.t]);
    const svg = d3.select(el).html('').append('svg').attr('viewBox', `0 0 ${W} ${H}`);
    const ink = css('--ink'), mute = css('--mute');
    svg.append('g').selectAll('rect').data(q).join('rect').attr('x', (d) => x(d.trimestre)).attr('width', x.bandwidth()).attr('y', (d) => y(d.er_mediana)).attr('height', (d) => y(0) - y(d.er_mediana)).attr('fill', '#ffd60a').attr('rx', 3)
      .on('mousemove', (ev, d) => showTip(ev, `<b>${d.trimestre.replace('-T', ' · T')}</b><div class="r"><span>Engagement</span><span>${F.pct2(d.er_mediana)}</span></div><div class="r"><span>Likes (mediana)</span><span>${F.int(d.likes_mediana)}</span></div><div class="r"><span>Vistas video (mediana)</span><span>${d.vistas_mediana ? F.int(d.vistas_mediana) : '—'}</span></div><div class="r"><span>Posts</span><span>${d.posts}</span></div>`)).on('mouseleave', hideTip);
    svg.append('g').selectAll('text').data(q).join('text').attr('x', (d) => x(d.trimestre) + x.bandwidth() / 2).attr('y', (d) => y(d.er_mediana) - 6).attr('text-anchor', 'middle').attr('font-size', 13).attr('fill', ink).attr('stroke', 'none').text((d) => F.num1(d.er_mediana));
    svg.append('g').selectAll('text').data(q).join('text').attr('x', (d) => x(d.trimestre) + x.bandwidth() / 2).attr('y', H - 6).attr('text-anchor', 'middle').attr('font-size', 12).attr('fill', mute).attr('stroke', 'none').text((d) => (W < 420 ? d.trimestre.slice(2, 4) + d.trimestre.slice(5) : d.trimestre.replace('-T', ' T')));
  };
  new ResizeObserver(drawQ).observe($('#trimestres'));
  // waffle de reacciones (resto mayor)
  const rc = D.reacciones_fb; const colR = ['#1877f2', '#f33e58', '#f7b125', '#ffd60a', '#a66cff', '#7c8b99', '#e9710f'];
  const base = rc.map((r) => Math.floor(r.pct)); let resto = 100 - d3.sum(base);
  rc.map((r, i) => [r.pct - base[i], i]).sort((a, b) => b[0] - a[0]).forEach(([, i]) => { if (resto > 0) { base[i]++; resto--; } });
  $('#waffle').innerHTML = rc.flatMap((r, i) => Array(base[i]).fill(`<i style="background:${colR[i]}"></i>`)).join('');
  $('#waffleLeg').innerHTML = rc.map((r, i) => `<div><i style="background:${colR[i]}"></i><span>${esc(r.reaccion)}</span><span>${F.int(r.cantidad)} · ${r.pct < 0.1 ? nf(2).format(r.pct) : F.num1(r.pct)} %</span></div>`).join('');
  $('#marcas').innerHTML = D.marcas.map((m) => `<span class="mk" title="${esc(m.cuenta)} · ${F.int(m.seguidores)} seguidores">${esc(m.nombre.split('|')[0].trim())}${m.verificada ? '<span class="ver" aria-label="verificada">✔</span>' : ''} <b>${m.posts}</b></span>`).join('');

  // ------------------------------------------------ autenticidad
  const cmax = d3.max(D.calidad, (c) => c.ic_hi);
  $('#calidad').innerHTML = D.calidad.map((c) => `<div class="hb${c.indicador.startsWith('Sospechosa') ? ' me' : ''}"><span class="lab">${esc(c.indicador)}</span><span class="tr"><i style="width:${(100 * c.pct) / cmax}%"></i><span class="ci" style="left:${(100 * c.ic_lo) / cmax}%;width:${(100 * (c.ic_hi - c.ic_lo)) / cmax}%"></span></span><span class="val">${F.pct1(c.pct)}</span></div>`).join('') +
    `<p class="note">Línea fina: IC 95 %. Mediana de quienes comentan: ${F.int(R.mediana_seguidores_comentaristas)} seguidores y ${F.int(R.mediana_posts_comentaristas)} publicaciones; ${F.pct1(R.pct_privadas)} tiene la cuenta privada, lo habitual en usuarios reales.</p>`;
  const sen = [
    {v: F.pct1(R.pct_spam_bot), l: `de los comentarios es spam o bot (IC ${F.num1(R.ic_spam_lo)}–${F.num1(R.ic_spam_hi)} %)`},
    {v: F.pct1(R.pct_copiados), l: `son textos copiados por 3 o más cuentas (${R.textos_copiados_3mas_autores} textos)`},
    {v: F.num2(R.comentarios_por_autor), l: `comentarios por autor: ${F.int(R.autores_unicos)} personas distintas`},
    {v: F.pct1(R.pct_top1_autores), l: 'de los comentarios lo escribe el 1 % más activo'},
    {v: F.pct1(R.seg_sin_foto_pct), l: `de una muestra de ${R.seguidores_muestra} seguidores recientes no tiene foto de perfil`},
    {v: F.pct1(R.seg_usuario_numerico_pct), l: 'de esa muestra tiene un usuario con 4 o más dígitos'},
  ];
  $('#senales').innerHTML = sen.map((s) => `<div class="mini"><div class="v">${esc(s.v)}</div><div class="l">${esc(s.l)}</div></div>`).join('');

  // ------------------------------------------------ explorador
  let fG = '', fS = '', fQ = '', page = 1; const PER = 12;
  { let sd = 20261201; const rnd = () => ((sd = (sd * 16807) % 2147483647) / 2147483647);
    D.comentarios.forEach((c) => { c._o = rnd(); }); D.comentarios.sort((a, b) => a._o - b._o); }
  const segName = {ig_propio: 'Instagram propio', fb_propio: 'Facebook propio', ig_terceros: 'ACTC / APAT', x: 'X'};
  const drawExp = () => {
    const q = fQ.trim().toLowerCase();
    const rows = D.comentarios.filter((c) => (!fG || c.grupo === fG) && (!fS || c.s === fS) && (!q || c.texto.toLowerCase().includes(q)));
    $('#expCount').textContent = `${F.int(rows.length)} comentarios`;
    $('#expCards').innerHTML = rows.slice(0, page * PER).map((c) => `<article class="card ${c.s}"><div>${esc(c.texto)}</div><div class="meta"><span>${esc(segName[c.seg])}</span><span>${esc(c.motivo)}</span><span>${fecha(c.fecha)}</span>${c.likes ? `<span>♥ ${F.int(c.likes)}</span>` : ''}</div></article>`).join('') || '<p class="note">No hay comentarios con ese filtro.</p>';
    $('#expMore').hidden = rows.length <= page * PER;
  };
  const wire = (id, set) => $$(`#${id} button`).forEach((b) => b.addEventListener('click', () => { $$(`#${id} button`).forEach((x) => x.classList.toggle('on', x === b)); set(b.dataset.v); page = 1; drawExp(); }));
  wire('fGrupo', (v) => { fG = v; }); wire('fSent', (v) => { fS = v; });
  $('#fQ').addEventListener('input', (e) => { fQ = e.target.value; page = 1; drawExp(); });
  $('#expMore').addEventListener('click', () => { page++; drawExp(); });
  drawExp();

  // ------------------------------------------------ medios
  $('#timeline').innerHTML = D.hitos.map((h) => `<li><span class="fl ${h.bandera}" aria-hidden="true"></span><div class="fecha">${fecha(h.fecha)}</div><div class="tt">${esc(h.titulo)}</div><p>${esc(h.detalle)}</p><a href="${esc(h.url)}" target="_blank" rel="noopener">${esc(h.fuente)} ↗</a></li>`).join('');

  // ------------------------------------------------ decision
  const feb = D.mensual.find((m) => m.mes === '2026-02'), nov = D.mensual.find((m) => m.mes === '2026-11');
  const benchS = D.benchmark.find((b) => b.es_santero), rank = D.benchmark.slice().sort((a, b) => b.er_mediana - a.er_mediana).findIndex((b) => b.es_santero) + 1;
  const top3 = D.marcas.filter((m) => m.verificada).slice(0, 4).map((m) => m.nombre.split('|')[0].trim()).join(', ');
  const negCom = D.motivos.filter((m) => m.grupo === 'comunidad' && m.sentimiento === 'neg').sort((a, b) => b.n - a.n)[0];
  const negExt = D.motivos.filter((m) => m.grupo === 'externo' && m.sentimiento === 'neg').sort((a, b) => b.n - a.n).slice(1, 3);
  $('#dPos').innerHTML = [
    `<b>Comunidad favorable:</b> ${F.pct1(SEG.ig_propio.pct_pos)} de comentarios positivos contra ${F.pct1(SEG.ig_propio.pct_neg)} negativos por publicación en Instagram (${SEG.ig_propio.unidades} posts).`,
    `<b>Engagement de primer nivel:</b> ${F.pct2(benchS.er_mediana)}, ${rank}° de ${D.benchmark.length} pilotos comparados. Mediana de ${F.int(R.vistas_mediana_video)} vistas por video.`,
    `<b>Audiencia auténtica:</b> ${F.pct1(calSos.pct)} de cuentas sospechosas y ${F.pct1(R.pct_spam_bot)} de spam. No hay señales de compra de interacción.`,
    `<b>Ya trabaja con marcas:</b> ${D.marcas.length} cuentas comerciales etiquetadas en el período, entre ellas ${esc(top3)}.`,
    `<b>Sin deterioro estructural:</b> la tendencia de negatividad en su comunidad no es significativa (${F.p(R.p_tendencia_comunidad)}).`,
  ].map((t) => `<li>${t}</li>`).join('');
  $('#dNeg').innerHTML = [
    `<b>El público general se da vuelta en los conflictos:</b> en medios, YouTube, TikTok y ACTC/APAT, ${F.pct1(R.ext_conf_neg)} de negativos contra ${F.pct1(R.ext_conf_pos)} de positivos durante las 3 polémicas del período. En tiempos normales: ${F.pct1(R.ext_normal_neg)} contra ${F.pct1(R.ext_normal_pos)}.`,
    `<b>Los comentarios de los medios son los más duros:</b> ${F.pct1(SEG.ig_medios.pct_neg)} de negativos en Instagram de medios, ${F.pct1(SEG.youtube.pct_neg)} en YouTube y ${F.pct1(SEG.tiktok.pct_neg)} en TikTok, frente a ${F.pct1(SEG.ig_propio.pct_neg)} en su Instagram.`,
    `<b>Facebook y X también son hostiles:</b> ${F.pct1(SEG.fb_propio.pct_neg)} de negativos en su Facebook; en X, ${F.pct1(R.x_neg_de_opinion)} de los tweets con opinión son negativos.`,
    `<b>La crítica tiene forma:</b> en su comunidad domina "${esc(negCom.etiqueta)}" (${F.pct1(negCom.pct)} de los negativos); afuera pesan ${negExt.map((m) => `"${esc(m.etiqueta)}" (${F.pct1(m.pct)})`).join(' y ')}.`,
    `<b>Conducta y exposición:</b> 2 sanciones u órdenes por maniobras en 2025, cruces públicos con Werner y Canapino, X protegida (${F.int(D.plataformas[2].seguidores)} seguidores) y retiro de los programas de automovilismo desde feb-2026.`,
  ].map((t) => `<li>${t}</li>`).join('');
  $('#dRec').innerHTML = [
    '<b>Medir de nuevo después del 6/12:</b> la definición del TC en La Plata es una nueva ventana de conflicto posible. Este tablero se regenera con los mismos scripts.',
    '<b>Activar en Instagram:</b> es donde está su comunidad y el sentimiento más favorable.',
    '<b>Blindar las fechas de definición:</b> el riesgo se concentra en ventanas identificables. Pausar activaciones de marca y tener mensajes acordados para esos días.',
    '<b>Contrato con cláusulas de conducta y comunicación:</b> los picos siguen a declaraciones, reclamos a comisarios y reacciones de su entorno.',
    '<b>Confirmar marca y equipo 2027:</b> en 2026 estuvo asociado a BMW, Volkswagen y Toyota (según la prensa).',
  ].map((t) => `<li>${t}</li>`).join('');
  $('#verdict').innerHTML = `<span class="lab">Veredicto</span>La percepción de imagen negativa es correcta solo en parte. Su comunidad es grande, real y claramente favorable (neto ${F.num1(SEG.ig_propio.neto)} puntos en Instagram, sin tendencia de deterioro). El público general del automovilismo lo valora en tiempos normales, pero <b>se da vuelta en cada conflicto</b>: ${F.pct1(R.ext_conf_neg)} de comentarios negativos en esas ventanas. Para una marca que habla al público general, ese es el riesgo real. Es acotado y predecible, y se gestiona con contrato, calendario y comunicación.`;

  // ------------------------------------------------ metodo
  const met = [
    {v: F.int(R.textos_recolectados), p: `textos recolectados en Instagram, Facebook y X (${R.spam_descartado} descartados por spam).`},
    {v: `κ = ${F.num2(R.kappa)}`, p: `Acuerdo entre dos codificaciones independientes sobre ${R.n_fiab} textos al azar (IC 95 % ${F.num2(R.kappa_lo)}–${F.num2(R.kappa_hi)}; ${F.pct1(R.acuerdo_pct)} de coincidencia).`},
    {v: `κ = ${F.num2(R.ext_kappa)}`, p: `Misma prueba de acuerdo sobre ${R.ext_n_fiab} comentarios de medios, YouTube y TikTok (IC 95 % ${F.num2(R.ext_kappa_lo)}–${F.num2(R.ext_kappa_hi)}).`},
    {v: 'IC 95 %', p: 'Wilson para proporciones; bootstrap por publicación (4.000 réplicas) para promedios.'},
    {v: 'Logit robusto', p: 'Regresión logística con errores agrupados por publicación para tendencias y comparación entre públicos.'},
    {v: F.int(R.posts_propios_analizados), p: 'publicaciones propias de Instagram del período, con likes, comentarios y vistas.'},
    {v: F.int(R.cuentas_muestra), p: 'perfiles de comentaristas elegidos al azar (semilla fija) para medir autenticidad.'},
    {v: F.int(R.ext_textos), p: 'comentarios del público externo ampliado: medios en Instagram, YouTube y TikTok.'},
  ];
  $('#metodoGrid').innerHTML = met.map((m) => `<div class="m"><div class="v">${esc(m.v)}</div><p>${esc(m.p)}</p></div>`).join('');
  $('#limites').innerHTML = [
    'Su cuenta de X está protegida: solo se analizan menciones y respuestas de terceros.',
    `El público externo ampliado (${F.int(R.ext_textos)} comentarios en ${R.ext_piezas} piezas de medios en Instagram, YouTube y TikTok) se eligió por búsqueda y cubre los momentos clave; no es exhaustivo. YouTube no da fecha exacta de cada comentario.`,
    'Las respuestas dentro de los hilos de comentarios no se descargaron.',
    'Los comentarios completos se tomaron de los posts con más conversación y de los hitos. Por eso las estimaciones principales promedian por publicación, para no sobrerrepresentar las polémicas.',
    'Instagram expone sin login solo una parte de los seguidores: la muestra de seguidores (n = ' + R.seguidores_muestra + ') es indicativa. La autenticidad se mide sobre todo en quienes comentan.',
    'No hay historial público de seguidores (SocialBlade no lo expone para esta cuenta), así que no se mide el crecimiento mes a mes.',
    'Los hechos de prensa salen de un relevamiento de medios argentinos con enlace a cada nota. Conviene releer las citas textuales en la fuente original antes de usarlas en un documento formal.',
    'La clasificación de sentimiento la hizo un modelo de lenguaje con un libro de códigos fijo, validada con doble codificación ciega.',
  ].map((t) => `<li>${esc(t)}</li>`).join('');

  // nav activa
  const links = $$('.nav-links a');
  const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) links.forEach((a) => a.classList.toggle('on', a.getAttribute('href') === '#' + e.target.id)); }), {rootMargin: '-45% 0px -50% 0px'});
  $$('main section[id]').forEach((s) => io.observe(s));
}
}
