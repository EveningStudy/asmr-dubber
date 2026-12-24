import { api, esc, t, dialog, startTask, settingsLink } from './session.js';

const tones = { warn: 'warn', fail: 'bad' };

// Only what needs a decision; checks that passed are not worth reading.
const checksHTML = (checks) =>
  checks
    .filter((check) => check.status in tones)
    .map(
      (check) =>
        `<div class="item" data-preflight="${esc(check.status)}"><span class="fl">${esc(t(check.title))}</span><span class="grow ${tones[check.status] || 'muted'}">${esc(t(check.message))}</span>${settingsLink(check.message)}</div>`,
    )
    .join('');

// Starts the works that are not finished, and only when the checks pass; a warning asks first, a failure explains.
export async function startBatchChecked(plans) {
  const result = await api('batch/preflight', { plans });
  if (!result.ok) {
    dialog('还不能开始', checksHTML(result.checks), '', null);
    return false;
  }
  if (result.checks.some((check) => check.status === 'warn')) {
    dialog('开始前检查', checksHTML(result.checks), '仍然开始', () => startTask('batch', { plans }, false));
    return false;
  }
  await startTask('batch', { plans }, false);
  return true;
}

export async function exportDiagnostics(identifier = '') {
  const result = await api('batch/diagnostics', { identifier });
  dialog(
    '导出诊断包',
    `<p>${t('日志里有本机路径，不含 API Key。')}</p>`,
    '保存',
    async () => {
      const link = document.createElement('a');
      link.href = result.url;
      link.download = 'ASMR-Dubber-diagnostics.zip';
      document.body.append(link);
      link.click();
      link.remove();
    },
  );
}
