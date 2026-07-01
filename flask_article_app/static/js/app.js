// ---------- Global micro-interactions ----------

// Theme toggle (Light / Dark) — persists in localStorage
(function initTheme(){
  function currentTheme(){
    return document.documentElement.getAttribute('data-theme') || 'light';
  }
  function applyTheme(theme){
    document.documentElement.setAttribute('data-theme', theme);
    try { localStorage.setItem('theme', theme); } catch(e){ /* storage disabled */ }
    document.dispatchEvent(new CustomEvent('themechange', { detail: { theme } }));
  }
  window.getCurrentTheme = currentTheme;
  window.applyTheme = applyTheme;

  document.addEventListener('DOMContentLoaded', () => {
    const btn = document.getElementById('themeToggle');
    if(!btn) return;
    btn.addEventListener('click', () => {
      const next = currentTheme() === 'dark' ? 'light' : 'dark';
      applyTheme(next);
    });
  });
})();

// Button ripple: track mouse to power the CSS radial glow inside .btn-dark
document.addEventListener('mousemove', (e) => {
  const t = e.target.closest('.btn-dark');
  if(!t) return;
  const r = t.getBoundingClientRect();
  t.style.setProperty('--mx', ((e.clientX - r.left) / r.width * 100) + '%');
  t.style.setProperty('--my', ((e.clientY - r.top) / r.height * 100) + '%');
});

// Animated stat counters — any element with [data-count]
function animateCount(el){
  const target = parseFloat(el.getAttribute('data-count')) || 0;
  const isFloat = String(target).includes('.');
  const dur = 900;
  const start = performance.now();
  const from = 0;
  function step(now){
    const p = Math.min(1, (now - start) / dur);
    const eased = 1 - Math.pow(1 - p, 3);
    const val = from + (target - from) * eased;
    el.textContent = isFloat ? val.toFixed(1) : Math.round(val).toLocaleString();
    if(p < 1) requestAnimationFrame(step);
    else el.textContent = isFloat ? target.toFixed(1) : target.toLocaleString();
  }
  requestAnimationFrame(step);
}
document.addEventListener('DOMContentLoaded', () => {
  const els = document.querySelectorAll('[data-count]');
  if('IntersectionObserver' in window){
    const obs = new IntersectionObserver((entries) => {
      entries.forEach(e => {
        if(e.isIntersecting){ animateCount(e.target); obs.unobserve(e.target); }
      });
    }, { threshold: .2 });
    els.forEach(el => obs.observe(el));
  } else {
    els.forEach(animateCount);
  }
});

// Simple markdown renderer (headings, bold, italic, lists, paragraphs)
window.renderMarkdown = function(md){
  if(!md) return '';
  // Escape HTML
  let s = md.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');

  // Headings
  s = s.replace(/^###\s+(.+)$/gm, '<h3>$1</h3>');
  s = s.replace(/^##\s+(.+)$/gm,  '<h2>$1</h2>');
  s = s.replace(/^#\s+(.+)$/gm,   '<h1>$1</h1>');

  // Bold / italic
  s = s.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
  s = s.replace(/\*([^*]+)\*/g,     '<em>$1</em>');

  // Unordered lists
  s = s.replace(/^(?:-|\*)\s+(.+)$/gm, '<li>$1</li>');
  s = s.replace(/(<li>[\s\S]+?<\/li>)(?!\s*<li>)/g, '<ul>$1</ul>');

  // Paragraphs (split by blank lines)
  const blocks = s.split(/\n{2,}/).map(b => {
    if(/^<(h1|h2|h3|ul|ol|blockquote)/.test(b.trim())) return b;
    return '<p>' + b.replace(/\n/g, '<br/>') + '</p>';
  });
  return blocks.join('\n');
};

// PDF download (jsPDF) — accepts HTML content and converts to plain text
window.downloadArticlePDF = function(title, htmlContent){
  const { jsPDF } = window.jspdf;
  const doc = new jsPDF({ unit: 'pt', format: 'a4' });
  const pageW = doc.internal.pageSize.getWidth();
  const pageH = doc.internal.pageSize.getHeight();
  const margin = 56;
  const usableW = pageW - margin*2;
  let y = margin;

  // Title (emoji-stripped for jsPDF)
  const safeTitle = (title || '').replace(/[^\x00-\xFF]/g, '').trim();
  doc.setFont('times', 'bold'); doc.setFontSize(22);
  const titleLines = doc.splitTextToSize(safeTitle, usableW);
  doc.text(titleLines, margin, y);
  y += titleLines.length * 26 + 6;

  // Divider
  doc.setDrawColor(200); doc.line(margin, y, pageW - margin, y); y += 18;

  // Convert HTML → structured blocks
  const wrap = document.createElement('div');
  wrap.innerHTML = htmlContent || '';
  const blocks = [];
  wrap.childNodes.forEach(node => {
    if(node.nodeType !== 1) return;
    const tag = node.tagName.toLowerCase();
    const text = (node.textContent || '').replace(/\s+/g, ' ').trim();
    if(!text) return;
    if(tag === 'h1' || tag === 'h2') blocks.push({ kind:'h2', text });
    else if(tag === 'h3')             blocks.push({ kind:'h3', text });
    else if(tag === 'ul' || tag === 'ol'){
      node.querySelectorAll('li').forEach(li => {
        const t = (li.textContent || '').replace(/\s+/g, ' ').trim();
        if(t) blocks.push({ kind:'li', text: t });
      });
    }
    else blocks.push({ kind:'p', text });
  });

  // Render blocks
  blocks.forEach(b => {
    const stripped = b.text.replace(/[^\x00-\xFF]/g, ''); // drop chars jsPDF can't render
    if(b.kind === 'h2'){
      if(y + 30 > pageH - margin){ doc.addPage(); y = margin; }
      y += 6;
      doc.setFont('times','bold'); doc.setFontSize(16);
      const lines = doc.splitTextToSize(stripped, usableW);
      lines.forEach(line => { if(y > pageH - margin){ doc.addPage(); y = margin; } doc.text(line, margin, y); y += 20; });
      y += 6;
    } else if(b.kind === 'h3'){
      if(y + 26 > pageH - margin){ doc.addPage(); y = margin; }
      doc.setFont('times','bold'); doc.setFontSize(13);
      const lines = doc.splitTextToSize(stripped, usableW);
      lines.forEach(line => { if(y > pageH - margin){ doc.addPage(); y = margin; } doc.text(line, margin, y); y += 17; });
      y += 4;
    } else if(b.kind === 'li'){
      doc.setFont('times','normal'); doc.setFontSize(12);
      const lines = doc.splitTextToSize('•  ' + stripped, usableW - 12);
      lines.forEach((line, i) => {
        if(y > pageH - margin){ doc.addPage(); y = margin; }
        doc.text(line, margin + (i === 0 ? 0 : 12), y); y += 16;
      });
    } else {
      doc.setFont('times','normal'); doc.setFontSize(12);
      const lines = doc.splitTextToSize(stripped, usableW);
      lines.forEach(line => { if(y > pageH - margin){ doc.addPage(); y = margin; } doc.text(line, margin, y); y += 16; });
      y += 8;
    }
  });

  // Footer pagination
  const total = doc.internal.pages.length - 1;
  for(let i=1; i<=total; i++){
    doc.setPage(i);
    doc.setFontSize(9); doc.setTextColor(150);
    doc.text(`Page ${i} of ${total} · Generated by ArticleStudio`, margin, pageH - 24);
  }

  const fileName = (title || 'article').replace(/[^a-z0-9]+/gi, '_').slice(0, 60).toLowerCase();
  doc.save(`${fileName || 'article'}.pdf`);
};

// Analytics dashboard → PDF report
window.exportAnalyticsPDF = function({ userName, totals, history, charts }){
  const { jsPDF } = window.jspdf;
  const doc = new jsPDF({ unit:'pt', format:'a4' });
  const pageW = doc.internal.pageSize.getWidth();
  const pageH = doc.internal.pageSize.getHeight();
  const margin = 48;
  const usableW = pageW - margin*2;
  let y = margin;

  // Header block
  doc.setFillColor(17,18,20);
  doc.rect(0, 0, pageW, 110, 'F');
  doc.setTextColor(179,240,74);
  doc.setFont('helvetica','bold'); doc.setFontSize(11);
  doc.text('ARTICLESTUDIO', margin, 42);
  doc.setTextColor(255,255,255);
  doc.setFont('times','bold'); doc.setFontSize(26);
  doc.text('Analytics report', margin, 78);
  doc.setFont('helvetica','normal'); doc.setFontSize(10);
  doc.setTextColor(214,211,198);
  const now = new Date();
  doc.text(`For ${userName}  ·  ${now.toLocaleString()}`, margin, 96);

  y = 150;
  doc.setTextColor(17,18,20);

  // Totals grid — 4 cards
  const cards = [
    ['Articles',   totals.articles],
    ['Downloads',  totals.downloads],
    ['Reading (min)', totals.reading_minutes],
    ['Generations', totals.generations],
  ];
  const cardW = (usableW - 3*12) / 4;
  const cardH = 78;
  cards.forEach((c, i) => {
    const x = margin + i*(cardW + 12);
    doc.setDrawColor(230,227,216);
    doc.setFillColor(255,255,255);
    doc.roundedRect(x, y, cardW, cardH, 10, 10, 'FD');
    doc.setFont('helvetica','normal'); doc.setFontSize(9);
    doc.setTextColor(107,114,128);
    doc.text(String(c[0]).toUpperCase(), x + 12, y + 22);
    doc.setFont('times','bold'); doc.setFontSize(24);
    doc.setTextColor(17,18,20);
    doc.text(String(c[1]), x + 12, y + 58);
  });
  y += cardH + 28;

  const addChart = (title, chart, height=220) => {
    if(y + height + 40 > pageH - margin){ doc.addPage(); y = margin; }
    doc.setFont('times','bold'); doc.setFontSize(14);
    doc.setTextColor(17,18,20);
    doc.text(title, margin, y);
    y += 12;
    try{
      const img = chart.toBase64Image('image/png', 1);
      // Preserve aspect
      const canvas = chart.canvas;
      const ratio = canvas.height / canvas.width;
      const imgW = usableW;
      const imgH = Math.min(height, imgW * ratio);
      doc.addImage(img, 'PNG', margin, y + 8, imgW, imgH);
      y += imgH + 24;
    } catch(e){
      doc.setFontSize(10); doc.setTextColor(150);
      doc.text('(chart unavailable)', margin, y + 20);
      y += 40;
    }
  };

  addChart('Articles by category', charts.pie, 240);
  addChart('Most searched topics', charts.bar, 240);
  addChart('Articles per day (last 14 days)', charts.line, 200);

  // Generation history table
  if(y + 60 > pageH - margin){ doc.addPage(); y = margin; }
  doc.setFont('times','bold'); doc.setFontSize(14);
  doc.setTextColor(17,18,20);
  doc.text('Generation history', margin, y); y += 18;

  doc.setFont('helvetica','bold'); doc.setFontSize(9);
  doc.setTextColor(107,114,128);
  doc.text('TOPIC', margin, y);
  doc.text('TYPE', margin + usableW*0.5, y);
  doc.text('ACTION', margin + usableW*0.72, y);
  doc.text('WHEN', margin + usableW*0.85, y);
  y += 6;
  doc.setDrawColor(230,227,216);
  doc.line(margin, y, pageW - margin, y);
  y += 14;

  doc.setFont('helvetica','normal'); doc.setFontSize(10);
  doc.setTextColor(58,61,67);
  if(!history || !history.length){
    doc.text('No history yet.', margin, y); y += 16;
  } else {
    history.forEach(h => {
      if(y > pageH - margin - 20){ doc.addPage(); y = margin; }
      const topicLines = doc.splitTextToSize(h.topic, usableW*0.48);
      doc.text(topicLines, margin, y);
      doc.text(h.article_type, margin + usableW*0.5, y);
      doc.text(h.action, margin + usableW*0.72, y);
      doc.text(h.created_at, margin + usableW*0.85, y);
      y += Math.max(14, topicLines.length * 12) + 6;
    });
  }

  // Footer pagination
  const total = doc.internal.pages.length - 1;
  for(let i=1; i<=total; i++){
    doc.setPage(i);
    doc.setFontSize(9); doc.setTextColor(150);
    doc.text(`Page ${i} of ${total}  ·  ArticleStudio analytics`, margin, pageH - 22);
  }

  const stamp = now.toISOString().slice(0,10);
  doc.save(`articlestudio_analytics_${stamp}.pdf`);
};

// Reading time tracker — sends chunks every 15s until unload
window.trackReadingTime = function(articleId){
  let elapsed = 0;
  let bucket = 0;
  let visible = !document.hidden;

  document.addEventListener('visibilitychange', () => { visible = !document.hidden; });

  const tick = setInterval(() => {
    if(visible){ elapsed += 1; bucket += 1; }
    if(bucket >= 15){
      const seconds = bucket; bucket = 0;
      fetch(`/api/articles/${articleId}/track-reading`, {
        method:'POST', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({ seconds })
      }).catch(()=>{});
    }
  }, 1000);

  window.addEventListener('beforeunload', () => {
    if(bucket > 0){
      navigator.sendBeacon(
        `/api/articles/${articleId}/track-reading`,
        new Blob([JSON.stringify({ seconds: bucket })], { type:'application/json' })
      );
    }
    clearInterval(tick);
  });
};
