import { needsCheck, isSilent } from './project_review.js';
import { $, state, api, t, esc, clock, field, dialog, guard, notice, startTask, flushSaves, projectBusy } from './session.js';

// The search box and the two filters above the table decide which rows are visible.
export function matchesRowFilter(sentence) {
  const query = $('#search').value.toLowerCase();
  const speaker = state.speakerFilter || 'all';
  const open = sentence.enabled && !isSilent(sentence);
  const filters = {
    all: () => true,
    check: () => needsCheck(sentence),
    translation: () => open && !sentence.target_text,
    tts: () => open && !sentence.tts_file,
    review: () => Boolean(sentence.script_review_note),
  };
  return (
    (speaker === 'all' || (speaker === '__none__' ? !sentence.speaker_id : sentence.speaker_id === speaker)) &&
    `${sentence.id} ${sentence.speaker_id ?? ''} ${sentence.source_text} ${sentence.target_text ?? ''}`.toLowerCase().includes(query) &&
    filters[state.filter]()
  );
}

const revisable = (sentence) => sentence.enabled && sentence.target_text;

function reviseDialog(selection) {
  const translated = state.project.sentences.filter(revisable);
  const visible = translated.filter(matchesRowFilter);
  const picked = selection.filter(revisable);
  const scopes = [
    [t('全部译文，{count} 句', { count: translated.length }), 'all', translated],
    [t('表格里显示的，{count} 句', { count: visible.length }), 'filtered', visible.length < translated.length ? visible : []],
    [t('选中的，{count} 句', { count: picked.length }), 'selected', picked],
  ].filter(([, , items]) => items.length);
  if (!scopes.length) throw new Error(t('还没有译文'));
  const start = picked.length > 1 ? 'selected' : scopes.some(([, value]) => value === 'filtered') ? 'filtered' : 'all';
  dialog(
    '按要求修改译文',
    '<textarea id="reviseInstruction" rows="3" maxlength="2000" data-placeholder="例如：语气再温柔一点，不要用“亲爱的”"></textarea>' +
      field('范围', `<select id="reviseScope">${scopes.map(([label, value]) => `<option value="${value}"${value === start ? ' selected' : ''}>${esc(label)}</option>`).join('')}</select>`) +
      `<label class="check"><input type="checkbox" id="reviseEdited">${t('手动改过的也改')}</label>`,
    '开始',
    async () => {
      const instruction = $('#reviseInstruction').value.trim();
      if (!instruction) throw new Error(t('先写要求'));
      const [, , items] = scopes.find(([, value]) => value === $('#reviseScope').value);
      await startTask('revise_translations', {
        sentence_ids: items.map((s) => s.id),
        instruction,
        include_edited: $('#reviseEdited').checked,
      });
    },
  );
  $('#reviseInstruction').focus();
}

export function renderProposals(project) {
  const box = $('#revisionProposals');
  const proposals = project.translation_proposals || [];
  box.hidden = !proposals.length;
  if (box.hidden) return;
  const sources = new Map(project.sentences.map((s) => [s.id, s]));
  const off = projectBusy() ? ' disabled' : '';
  const pair = (name, id) =>
    `<div class="pair"><button type="button" class="btn small" data-${name}="accept"${id}${off}>${t(id ? '采用' : '全部采用')}</button><button type="button" class="btn small" data-${name}="reject"${id}${off}>${t(id ? '不改' : '都不改')}</button></div>`;
  const items = proposals.map((p) => {
    const at = clock(sources.get(p.id)?.start_seconds);
    return (
      `<li title="${esc(p.instruction)}"><button type="button" class="link num" data-locate="${esc(p.id)}">${at}</button>` +
      `<div><del>${esc(p.old_zh)}</del></div><div>${p.kind === 'sound' ? `<i>${t('不配音')}</i>` : esc(p.new_zh)}</div>` +
      `${pair('proposal', ` data-id="${esc(p.id)}"`)}</li>`
    );
  });
  box.innerHTML = `<h3>${t('{count} 处修改', { count: proposals.length })}</h3>${pair('proposal-all', '')}<ul class="proposals">${items.join('')}</ul>`;
}

async function resolve(accept, reject) {
  await flushSaves();
  const result = await api('projects/proposals', {
    project: state.project.manifest,
    revision: state.project.revision,
    accept,
    reject,
  });
  state.project = result;
  window.dispatchEvent(new Event('project-changed'));
  if (result.proposal_result.stale)
    notice(t('{count} 句的译文在这之间改过，没有替换', { count: result.proposal_result.stale }), true);
}

export function initializeRevise(selection) {
  $('#reviseTranslations').onclick = guard(() => {
    if (projectBusy()) throw new Error(t('请等当前任务结束后再操作。'));
    reviseDialog(selection());
  });
  $('#revisionProposals').addEventListener(
    'click',
    guard(async (event) => {
      const all = event.target.closest('[data-proposal-all]');
      const one = event.target.closest('[data-proposal]');
      if (!all && !one) return;
      const ids = all ? state.project.translation_proposals.map((p) => p.id) : [one.dataset.id];
      const accepting = (all || one).dataset[all ? 'proposalAll' : 'proposal'] === 'accept';
      await resolve(accepting ? ids : [], accepting ? [] : ids);
    }),
  );
}
