import { $, state, api, esc, t, dialog, isActive, startTask, guard } from './session.js';
import { inAppWindow, postToWindow } from './desktop.js';

let release = null;

export function renderUpdate() {
  const box = $('#updateFoot');
  const running = state.tasks.find((task) => task.kind === 'update' && isActive(task));
  if (running) {
    const percent = running.total > 0 ? Math.round((running.current / running.total) * 100) : 0;
    box.textContent = `${t('正在下载新版本')} ${percent}%`;
  } else if (!release) {
    box.textContent = '';
  } else if (release.error) {
    box.innerHTML = `<span class="muted">${t('检查更新失败')}</span> <a href="${esc(release.page)}" target="_blank" rel="noopener">${t('手动下载')}</a>`;
  } else if (release.newer) {
    box.innerHTML = `<button class="btn" id="updateButton">${esc(t('更新到 {version}', { version: release.latest }))}</button>`;
  } else {
    box.innerHTML = `<span class="muted">${t('已是最新版本')}</span>`;
  }
}

export async function refreshUpdate() {
  try {
    release = await api('updates/check');
  } catch {
    release = null;
  }
  renderUpdate();
}

export function updateFinished(task) {
  const restart = inAppWindow() ? async () => postToWindow({ type: 'restart' }) : null;
  dialog('更新完成', `<p>${esc(t(task.result.message))}</p>`, restart ? '立即重启' : '', restart);
}

export function initializeUpdates() {
  document.addEventListener(
    'click',
    guard(async (event) => {
      if (!event.target.closest('#updateButton')) return;
      const link = `<a href="${esc(release.page)}" target="_blank" rel="noopener">${t('手动下载')}</a>`;
      const title = t('更新到 {version}', { version: release.latest });
      if (!release.automatic) {
        dialog(title, `<p>${t('这种安装方式要手动更新。')} ${link}</p>`, '', null);
        return;
      }
      dialog(title, `<p>${t('作品、模型和设置会保留，更新期间不要退出程序。')} ${link}</p>`, '下载并安装', async () => {
        await startTask('update', {}, false);
      });
    }),
  );
  // The check goes out to GitHub and must never hold up the interface.
  refreshUpdate();
  window.addEventListener('settings-changed', renderUpdate);
}
