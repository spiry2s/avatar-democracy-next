/* Bill Analyzer — Avatar Democracy frontend */

const uploadZone = document.getElementById('upload-zone');
const fileInput = document.getElementById('file-input');
const fileInfo = document.getElementById('file-info');
const fileName = document.getElementById('file-name');
const fileClear = document.getElementById('file-clear');
const billUrl = document.getElementById('bill-url');
const textInput = document.getElementById('text-input');
const titleInput = document.getElementById('title-input');
const analyzeBtn = document.getElementById('analyze-btn');
const statusEl = document.getElementById('status');
const statusPrimary = document.getElementById('status-primary');
const statusSecondary = document.getElementById('status-secondary');
const errorEl = document.getElementById('error');
const errorText = document.getElementById('error-text');
const resultsEl = document.getElementById('results');
const resultsTitle = document.getElementById('results-title');
const downloadJson = document.getElementById('download-json');

let activeTab = 'upload';
let selectedFile = null;
let lastAnalysis = null;

// ── Tab switching ────────────────────────────────────────────────────────────

document.querySelectorAll('.tab').forEach(tab => {
  tab.addEventListener('click', () => {
    activeTab = tab.dataset.tab;
    document.querySelectorAll('.tab').forEach(t => t.classList.toggle('active', t === tab));
    document.querySelectorAll('.tab-content').forEach(c =>
      c.classList.toggle('active', c.id === `tab-${activeTab}`)
    );
    updateAnalyzeBtn();
  });
});

// ── Upload zone ──────────────────────────────────────────────────────────────

uploadZone.addEventListener('click', () => fileInput.click());

uploadZone.addEventListener('dragover', e => {
  e.preventDefault();
  uploadZone.classList.add('drag-over');
});

uploadZone.addEventListener('dragleave', () => uploadZone.classList.remove('drag-over'));

uploadZone.addEventListener('drop', e => {
  e.preventDefault();
  uploadZone.classList.remove('drag-over');
  const file = e.dataTransfer.files[0];
  if (file) setFile(file);
});

fileInput.addEventListener('change', () => {
  if (fileInput.files[0]) setFile(fileInput.files[0]);
});

fileClear.addEventListener('click', () => {
  selectedFile = null;
  fileInput.value = '';
  fileInfo.classList.add('hidden');
  uploadZone.classList.remove('hidden');
  updateAnalyzeBtn();
});

function setFile(file) {
  if (!file.name.endsWith('.pdf')) {
    showError('Only PDF files are supported for upload. Use "Paste text" for other formats.');
    return;
  }
  selectedFile = file;
  const sizeMB = (file.size / 1024 / 1024).toFixed(1);
  fileName.textContent = `${file.name} (${sizeMB} MB)`;
  fileInfo.classList.remove('hidden');
  uploadZone.classList.add('hidden');
  updateAnalyzeBtn();
}

// ── Enable/disable analyze button ────────────────────────────────────────────

textInput.addEventListener('input', updateAnalyzeBtn);
billUrl.addEventListener('input', updateAnalyzeBtn);

function updateAnalyzeBtn() {
  const hasContent = activeTab === 'upload'
    ? selectedFile !== null || billUrl.value.trim().length > 0
    : textInput.value.trim().length >= 100;
  analyzeBtn.disabled = !hasContent;
}

// ── Analysis ─────────────────────────────────────────────────────────────────

analyzeBtn.addEventListener('click', async () => {
  hideError();
  resultsEl.classList.add('hidden');

  const formData = new FormData();
  let loadingMode = 'analyze';

  if (activeTab === 'upload') {
    const url = billUrl.value.trim();
    if (selectedFile && url) {
      showError('Use either a PDF or a link, not both.');
      return;
    }
    if (url) {
      formData.append('url', url);
      loadingMode = 'url';
    } else if (selectedFile) {
      formData.append('file', selectedFile);
    } else {
      showError('Select a PDF or paste a bill link.');
      return;
    }
  } else {
    const text = textInput.value.trim();
    if (!text) { showError('Please paste some bill text.'); return; }
    if (text.length < 100) { showError('Text too short — paste more of the bill.'); return; }
    formData.append('text', text);
  }

  setLoading(true, loadingMode);

  try {
    const res = await apiFetch('/api/analyze', { method: 'POST', body: formData });
    if (!res.ok) {
      const err = await res.json().catch(() => ({ detail: `HTTP ${res.status}` }));
      throw new Error(err.detail || `HTTP ${res.status}`);
    }
    const data = await res.json();
    lastAnalysis = data.analysis;
    renderResults(data.analysis, data.source_chars);
  } catch (err) {
    showError(err.message);
  } finally {
    setLoading(false);
  }
});

function setLoading(on, mode) {
  statusEl.classList.toggle('hidden', !on);
  if (on) {
    analyzeBtn.disabled = true;
    if (mode === 'url') {
      statusPrimary.textContent = 'Fetching the bill…';
      statusSecondary.textContent = 'Reading the official source, then analyzing. This may take 30–60 seconds.';
    } else {
      statusPrimary.textContent = 'Analyzing…';
      statusSecondary.textContent = 'This may take 30–60 seconds for long bills.';
    }
  } else {
    updateAnalyzeBtn();
  }
}

// ── Download JSON ─────────────────────────────────────────────────────────────

downloadJson.addEventListener('click', () => {
  if (!lastAnalysis) return;
  const blob = new Blob([JSON.stringify(lastAnalysis, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = 'bill-analysis.json';
  a.click();
  URL.revokeObjectURL(url);
});

document.getElementById('vote-analysis').addEventListener('click', () => {
  if (!lastAnalysis || typeof lastAnalysis !== 'object') return;
  try {
    sessionStorage.setItem(window.VOTE_HANDOFF_KEY, JSON.stringify({ v: 1, analysis: lastAnalysis }));
  } catch (err) {
    showError('Could not open the vote page with this analysis. Use Vote and analyze the bill there.');
    return;
  }
  window.location.assign('/vote');
});

// ── Render results ────────────────────────────────────────────────────────────

function renderResults(a, sourceChars) {
  // Title
  resultsTitle.textContent = a.title || 'Analysis';
  renderGroundingBanner(a);

  const titleBadge = a.title_grounded === false
    ? '<p><span class="sig-badge sig-high">title ungrounded</span> <span class="muted">Shown here. Withheld from the Avatar, the chamber, and the conflict check.</span></p>'
    : (a.title_grounded === true
      ? '<p><span class="sig-badge sig-low">title grounded</span></p>'
      : '');
  const summaryBadge = a.plain_summary_grounded === false
    ? '<p><span class="sig-badge sig-high">summary ungrounded</span> <span class="muted">Shown here, withheld from the Avatar.</span></p>'
    : (a.plain_summary_grounded === true
      ? '<p><span class="sig-badge sig-low">summary grounded</span></p>'
      : '');

  // Summary
  document.getElementById('summary-body').innerHTML =
    titleBadge + renderQuote({
      quote: a.title_quote,
      grounded: a.title_grounded,
      grounding_reason: a.title_grounding_reason,
    }) + summaryBadge + `<p>${escHtml(a.plain_summary)}</p>` + renderQuote({
      quote: a.plain_summary_quote,
      grounded: a.plain_summary_grounded,
      grounding_reason: a.plain_summary_grounding_reason,
    }) + renderMetadata(a.metadata, sourceChars);

  renderComparison(a.model_comparison);

  // Sections
  const sectionsCard = document.getElementById('sections-card');
  const sectionsBody = document.getElementById('sections-body');
  const sectionsCount = document.getElementById('sections-count');
  if (a.sections && a.sections.length) {
    sectionsCount.textContent = a.sections.length;
    sectionsBody.innerHTML = a.sections.map(s => {
      return `<div class="section-item${claimMark(s.grounded)}">
        <div class="section-header">
          <span class="section-id">${escHtml(s.section_id || '')}</span>
          <span class="section-heading">${escHtml(s.heading || '')}</span>
          <span class="sig-badge ${allowClass(SIG_CLASSES, s.significance, 'sig-medium')}">${escHtml(s.significance || 'medium')}</span>
          ${groundBadge(s)}
        </div>
        <p>${escHtml(s.summary || '')}</p>
        ${s.significance_reason ? `<p class="muted">${escHtml(s.significance_reason)}</p>` : ''}
        ${renderQuote(s)}
      </div>`;
    }).join('');
    sectionsCard.classList.remove('hidden');
  } else {
    sectionsCard.classList.add('hidden');
  }

  // Red flags
  const redFlagsCard = document.getElementById('redflags-card');
  const redFlagsBody = document.getElementById('redflags-body');
  const redFlagsCount = document.getElementById('redflags-count');
  if (a.red_flags && a.red_flags.length) {
    const sorted = [...a.red_flags].sort((x, y) =>
      ({ high: 0, medium: 1, low: 2 }[x.severity] ?? 3) -
      ({ high: 0, medium: 1, low: 2 }[y.severity] ?? 3)
    );
    redFlagsCount.textContent = sorted.length;
    redFlagsBody.innerHTML = sorted.map(f => {
      return `<div class="flag-item ${allowClass(FLAG_CLASSES, f.severity, 'flag-medium')}${claimMark(f.grounded)}">
        <div class="flag-header">
          <span class="sig-badge ${allowClass(SIG_CLASSES, f.severity, 'sig-medium')}">${escHtml(f.severity || 'medium')}</span>
          <span class="flag-type">${escHtml(f.type || '')}</span>
          <span class="muted">in ${escHtml(f.section || '?')}</span>
          ${groundBadge(f)}
        </div>
        <p>${escHtml(f.description || '')}</p>
        ${renderQuote(f)}
      </div>`;
    }).join('');
    redFlagsCard.classList.remove('hidden');
  } else {
    redFlagsCard.classList.add('hidden');
  }

  // Beneficiaries
  const benCard = document.getElementById('beneficiaries-card');
  const benBody = document.getElementById('beneficiaries-body');
  const claims = Array.isArray(a.beneficiary_claims) ? a.beneficiary_claims : null;
  const b = a.beneficiaries || {};
  const hasBen = claims
    ? claims.length > 0
    : (b.benefits?.length || b.costs?.length || b.regulated?.length);
  if (hasBen) {
    let html = '<div class="ben-grid">';
    const groups = [
      ['benefits', 'Benefits'],
      ['costs', 'Costs / pays'],
      ['regulated', 'Regulated'],
    ];
    for (const [key, label] of groups) {
      if (claims) {
        const items = claims.filter(c => c.group === key);
        if (!items.length) continue;
        html += `<div><h4>${label}</h4><ul>${items.map(c => {
          return `<li class="${claimMark(c.grounded).trim()}">${groundBadge(c)} ${escHtml(c.claim || '')}${renderQuote(c)}</li>`;
        }).join('')}</ul></div>`;
      } else if (b[key]?.length) {
        html += `<div><h4>${label}</h4><ul>${b[key].map(x => `<li>${escHtml(x)}</li>`).join('')}</ul></div>`;
      }
    }
    html += '</div>';
    benBody.innerHTML = html;
    benCard.classList.remove('hidden');
  } else {
    benCard.classList.add('hidden');
  }

  resultsEl.classList.remove('hidden');
  resultsEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function renderComparison(report) {
  const card = document.getElementById('comparison-card');
  const body = document.getElementById('comparison-body');
  if (!card || !body) return;
  if (!report || !report.enabled) {
    card.classList.add('hidden');
    body.innerHTML = '';
    return;
  }

  const onlyPrimary = report.sections_only_primary || [];
  const onlyComparison = report.sections_only_comparison || [];
  const different = report.sections_materially_different || [];
  const flagsPrimary = report.red_flags_only_primary || [];
  const flagsComparison = report.red_flags_only_comparison || [];
  const benefits = report.beneficiary_differences || [];
  const conflicts = report.beneficiary_group_conflicts || [];
  const high = report.high_severity_disagreements || [];
  const any = onlyPrimary.length || onlyComparison.length || different.length
    || flagsPrimary.length || flagsComparison.length || benefits.length
    || conflicts.length || high.length;

  let html = `<p class="compare-models">${escHtml(vendorLabel(report.primary))} compared with ${escHtml(vendorLabel(report.comparison))}.</p>`;
  if (report.policy_label) html += `<p>${escHtml(report.policy_label)}</p>`;
  if (report.note) html += `<p class="muted">${escHtml(report.note)}</p>`;
  if (!any) {
    html += '<p>The two analyses did not disagree on sections, red flags, or who benefits and who pays.</p>';
  }

  if (high.length) {
    html += '<div class="compare-block"><h4>High-severity red flags that disagree</h4>';
    html += high.map(item => {
      const who = item.kind === 'content'
        ? 'Conclusions contradict'
        : item.kind === 'severity'
        ? (item.raised_by === 'primary' ? 'Primary rates high' : 'Comparison rates high')
        : (item.raised_by === 'primary' ? 'Primary only' : 'Comparison only');
      const extra = item.kind === 'severity'
        ? `<p class="muted">The other model rates this ${escHtml(item.other_severity || 'lower')}.</p>`
        : '';
      return `<div class="compare-item">
        <div class="flag-header">
          <span class="compare-side">${escHtml(who)}</span>
          <span class="sig-badge sig-high">high</span>
          <span class="flag-type">${escHtml(item.type || '')}</span>
          <span class="muted">in ${escHtml(item.section || (item.targets_all ? 'the whole bill' : '?'))}</span>
        </div>
        <p>${escHtml(item.description || '')}</p>
        ${extra}
        ${quoteLine(item.quote, item.quote_grounded)}
      </div>`;
    }).join('');
    html += '</div>';
  }

  html += sectionList('Sections only the primary model covered', onlyPrimary);
  html += sectionList('Sections only the comparison model covered', onlyComparison);
  if (different.length) {
    html += '<div class="compare-block"><h4>Sections summarized differently</h4>';
    html += different.map(row => `<div class="compare-item">
      <div class="flag-header">
        <span class="section-id">${escHtml(row.section_id || '')}</span>
        <span class="muted">matched by ${escHtml(matchLabel(row.matched_by))}</span>
      </div>
      <p><span class="compare-side">Primary</span> ${escHtml(row.primary_summary || '')}</p>
      ${quoteLine(row.primary_quote, row.primary_quote_grounded)}
      <p><span class="compare-side">Comparison</span> ${escHtml(row.comparison_summary || '')}</p>
      ${quoteLine(row.comparison_quote, row.comparison_quote_grounded)}
    </div>`).join('');
    html += '</div>';
  }

  html += flagList('Red flags only the primary model raised', flagsPrimary, 'Primary');
  html += flagList('Red flags only the comparison model raised', flagsComparison, 'Comparison');

  if (benefits.length || conflicts.length) {
    html += '<div class="compare-block"><h4>Who benefits and who pays</h4>';
    conflicts.forEach(row => {
      html += `<div class="compare-item">
        <p>${escHtml(row.claim || '')}</p>
        <p class="muted">Primary lists this under ${escHtml(groupLabel(row.primary_group))}; the comparison model lists it under ${escHtml(groupLabel(row.comparison_group))}. Matched by ${escHtml(matchLabel(row.matched_by))}.</p>
        ${quoteLine(row.primary_quote, row.primary_quote_grounded)}
        ${row.comparison_quote && row.comparison_quote !== row.primary_quote ? quoteLine(row.comparison_quote, row.comparison_quote_grounded) : ''}
      </div>`;
    });
    benefits.forEach(row => {
      html += `<div class="compare-item"><p class="compare-side">${escHtml(groupLabel(row.group))}</p>`;
      (row.only_primary || []).forEach(claim => {
        html += `<p>Primary only: ${escHtml(claim.claim || '')}</p>${quoteLine(claim.quote, claim.quote_grounded)}`;
      });
      (row.only_comparison || []).forEach(claim => {
        html += `<p>Comparison only: ${escHtml(claim.claim || '')}</p>${quoteLine(claim.quote, claim.quote_grounded)}`;
      });
      html += '</div>';
    });
    html += '</div>';
  }

  body.innerHTML = html;
  card.classList.remove('hidden');
}

function vendorLabel(info) {
  if (!info) return 'model';
  const id = info.provider || '';
  const name = id === 'openai' ? 'OpenAI-compatible' : (id === 'anthropic' ? 'Anthropic' : id || 'model');
  return info.model ? `${name} · ${info.model}` : name;
}

function matchLabel(how) {
  if (how === 'section_id') return 'section id';
  if (how === 'quote') return 'quote';
  if (how === 'text_overlap') return 'text overlap';
  return how || 'text';
}

function groupLabel(group) {
  if (group === 'benefits') return 'benefits';
  if (group === 'costs') return 'costs / pays';
  if (group === 'regulated') return 'regulated';
  return group || 'unspecified';
}

function quoteLine(quote, grounded) {
  if (!quote) return '';
  let tag = '';
  if (grounded === true) tag = ' <span class="muted">(verbatim quote)</span>';
  else if (grounded === false) tag = ' <span class="muted">(quote not found in the bill)</span>';
  return `<p class="compare-quote">${escHtml(quote)}${tag}</p>`;
}

function sectionList(title, rows) {
  if (!rows.length) return '';
  return `<div class="compare-block"><h4>${escHtml(title)}</h4>${rows.map(row => `<div class="compare-item">
    <div class="flag-header">
      <span class="section-id">${escHtml(row.section_id || '')}</span>
      <span class="section-heading">${escHtml(row.heading || '')}</span>
    </div>
    <p>${escHtml(row.summary || '')}</p>
    ${quoteLine(row.quote, row.quote_grounded)}
  </div>`).join('')}</div>`;
}

function flagList(title, rows, side) {
  if (!rows.length) return '';
  return `<div class="compare-block"><h4>${escHtml(title)}</h4>${rows.map(flag => `<div class="compare-item">
    <div class="flag-header">
      <span class="compare-side">${escHtml(side)}</span>
      <span class="sig-badge ${allowClass(SIG_CLASSES, flag.severity, 'sig-medium')}">${escHtml(flag.severity || 'medium')}</span>
      <span class="flag-type">${escHtml(flag.type || '')}</span>
      <span class="muted">in ${escHtml(flag.section || '?')}</span>
    </div>
    <p>${escHtml(flag.description || '')}</p>
    ${quoteLine(flag.quote, flag.quote_grounded)}
  </div>`).join('')}</div>`;
}

function oversizeNote(t) {
  if (t && t.message) return t.message;
  const original = Number(t && t.original_chars) || 0;
  const analyzed = Number(t && t.analyzed_chars) || 0;
  if (original > 0 && analyzed > 0 && analyzed < original) {
    let pct = Math.round((100 * analyzed) / original);
    if (pct <= 0) pct = 1;
    if (pct >= 100) pct = 99;
    return `This bill is very long; only the first ${pct}% was analyzed.`;
  }
  return 'This bill is very long; only part of it was analyzed.';
}

function renderGroundingBanner(a) {
  const el = document.getElementById('grounding-banner');
  if (!el) return;
  const blocks = [];
  const t = a.truncation || {};
  if (t.blocking) {
    blocks.push(`<div class="grounding-banner blocking"><strong>Incomplete analysis.</strong> ${escHtml(t.message || 'The bill was truncated.')}</div>`);
  } else if (t.truncated) {
    blocks.push(`<div class="grounding-banner warning">${escHtml(oversizeNote(t))}</div>`);
  } else if (t.chunked) {
    blocks.push(`<div class="grounding-banner info">${escHtml(t.message || 'The bill was analyzed in sections.')}</div>`);
  }
  const g = a.grounding || {};
  const un = (g.sections_ungrounded || 0) + (g.red_flags_ungrounded || 0) + (g.beneficiary_claims_ungrounded || 0);
  if (un > 0) {
    const high = g.high_severity_ungrounded_flags
      ? ' An ungrounded high-severity flag blocks a yes or no vote on the sections it names.'
      : '';
    blocks.push(
      `<div class="grounding-banner warning"><strong>${un} ungrounded claim${un === 1 ? '' : 's'}.</strong> `
      + `A quote was missing or was not found verbatim in the bill. Those claims stay visible below and are withheld from the Avatar.${escHtml(high)}</div>`
    );
  }
  el.innerHTML = blocks.join('');
}

function groundBadge(item) {
  if (!item || item.grounded == null) return '';
  if (item.grounded === true) return '<span class="sig-badge sig-low">grounded</span>';
  return '<span class="sig-badge sig-high">ungrounded</span>';
}

function reasonLabel(reason) {
  if (reason === 'missing_quote') return 'No quote was provided.';
  if (reason === 'quote_not_in_source') return 'Quoted text was not found in the bill.';
  if (reason === 'quote_too_short') return 'Fewer than 40 letters, digits, or punctuation. Invisible padding does not count.';
  if (reason === 'title_not_in_quote') return 'The title wording does not appear inside its quote.';
  if (reason === 'quote_not_in_section') return 'Quote was not found in the cited section.';
  if (reason === 'section_unmatched') return 'Section id does not match a heading in the bill.';
  if (reason === 'section_ambiguous') return 'Section id matches more than one heading, or names the whole bill.';
  if (reason === 'quote_outside_analyzed_text') return 'Quote appears only in text that was not sent for analysis.';
  if (reason === 'outside_analyzed_part') return 'Quote is in the bill, but only in the part that was not analyzed, so it is not counted as checked.';
  if (reason === 'exact' || reason === 'exact_offset') return 'Matches the cited text.';
  if (reason === 'ellipsis') return 'Matches the cited text across an ellipsis.';
  if (reason === 'truncation_prefix') return 'Found in the analyzed excerpt; it continues where the excerpt was cut.';
  if (reason === 'name_not_in_bill') return 'A name in this text does not appear in the bill.';
  return reason || '';
}

function renderQuote(item) {
  if (!item || (item.grounded == null && !item.quote)) return '';
  const offsets = item.grounded === true && item.quote_start != null && item.quote_end != null
    ? `<span class="quote-meta">characters ${escHtml(item.quote_start)}–${escHtml(item.quote_end)}</span>`
    : '';
  const reason = item.grounding_reason
    ? `<span class="quote-meta">${escHtml(reasonLabel(item.grounding_reason))}</span>`
    : '';
  const quote = item.quote
    ? `<blockquote class="bill-quote">${escHtml(item.quote)}</blockquote>`
    : '<p class="muted">No verbatim quote was provided.</p>';
  return `<div class="quote-block">${reason}${offsets}${quote}</div>`;
}

function renderMetadata(m, sourceChars) {
  if (!m) return '';
  const items = [];
  if (m.primary_subject) items.push(['Subject', m.primary_subject]);
  if (m.complexity) items.push(['Complexity', m.complexity]);
  if (m.estimated_pages) items.push(['Est. pages', m.estimated_pages]);
  if (m.your_confidence) items.push(['Confidence', m.your_confidence]);
  if (sourceChars) items.push(['Source length', `${sourceChars.toLocaleString()} chars`]);
  if (!items.length) return '';
  return `<div class="meta-grid">${items.map(([k, v]) =>
    `<div class="meta-item"><span class="meta-key">${escHtml(k)}</span><span class="meta-val">${escHtml(String(v))}</span></div>`
  ).join('')}</div>`;
}

// ── Utilities ─────────────────────────────────────────────────────────────────

function showError(msg) {
  errorText.textContent = msg;
  errorEl.classList.remove('hidden');
  errorEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function hideError() {
  errorEl.classList.add('hidden');
}

function escHtml(s) {
  if (s == null) return '';
  return String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}
