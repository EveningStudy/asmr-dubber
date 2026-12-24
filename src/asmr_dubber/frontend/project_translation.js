import { $, state, api, t, guard, esc, clock, dialog, projectBusy, startTask } from './session.js';
import { initializeRevise, renderProposals } from './project_revise.js';

export function renderTranslationPanels(project) {
  renderRecovery(project);
  renderTranslationResult(project);
  renderProposals(project);
  renderBackup(project);
}

const located = (s, text) =>
  `<li><button type="button" class="link num" data-locate="${esc(s.id)}">${clock(s.start_seconds)}</button><span>${esc(text)}</span></li>`;

// Only what still needs a decision: failed lines, and translations too long for their place.
export function renderTranslationResult(project) {
  const box = $('#translationResult');
  const failed = project.sentences.filter((s) => s.enabled && s.status === 'translation_failed');
  const tooLong = project.sentences.filter(
    (s) => s.enabled && s.target_text && (s.translation_warning || '').includes('超出时长预算'),
  );
  box.hidden = !failed.length && !tooLong.length;
  if (box.hidden) return;
  const off = projectBusy() ? ' disabled' : '';
  box.className = 'result';
  box.innerHTML =
    (failed.length
      ? `<h3 class="bad">${t('{count} 句翻译失败', { count: failed.length })}</h3><ul>${failed.slice(0, 30).map((s) => located(s, s.error || '')).join('')}</ul><div class="pair"><button type="button" class="btn" data-task="translate"${off}>${t('重试')}</button><button type="button" class="btn" id="disableFailed"${off}>${t('不处理这些句子')}</button></div>`
      : '') +
    (tooLong.length
      ? `<h3 class="warn">${t('{count} 句译文偏长', { count: tooLong.length })}</h3><ul>${tooLong.slice(0, 30).map((s) => located(s, s.target_text)).join('')}</ul><button type="button" class="btn wide" id="compressTooLong"${off}>${t('全部缩短')}</button>`
      : '');
}

export function renderBackup(project) {
  const backup = project.translation_backup;
  $('#restoreBackup').hidden = !backup;
  if (backup) $('#restoreBackup').textContent = t('恢复上一版译文');
}

export function renderRecovery(project) {
  const count = (project.recoverable_translations || []).length;
  $('#restoreTranslations').hidden = !count;
  $('#restoreTranslations').textContent = t('恢复误跳过的 {count} 句', { count });
}

export function initializeTranslation({ saveRows, renderProject, selection }) {
  initializeRevise(selection);
  $('#restoreBackup').onclick = guard(() =>
    dialog(
      '恢复上一版译文',
      `<p>${t('回到上次全部重新翻译之前的 {count} 句译文。', { count: state.project.translation_backup.count })}</p>`,
      '恢复',
      () => startTask('restore_translations'),
    ),
  );
  document.addEventListener('click', (event) => {
    const target = event.target.closest('[data-locate]');
    if (target) window.dispatchEvent(new CustomEvent('locate-sentence', { detail: target.dataset.locate }));
  });
  const changeAndReload = async (change) => {
    state.project.sentences.forEach(change);
    await saveRows();
    state.project = await api('projects/get', { project: state.project.manifest });
    renderProject();
  };
  $('#translationResult').addEventListener(
    'click',
    guard(async (event) => {
      if (event.target.closest('#compressTooLong')) await startTask('translate', { compress: true });
      if (event.target.closest('#disableFailed'))
        await changeAndReload((sentence) => {
          if (sentence.enabled && sentence.status === 'translation_failed') sentence.enabled = false;
        });
    }),
  );
  $('#restoreTranslations').onclick = guard(async () => {
    const ids = new Set(state.project.recoverable_translations || []);
    await changeAndReload((sentence) => {
      if (ids.has(sentence.id)) sentence.enabled = true;
    });
  });
}
