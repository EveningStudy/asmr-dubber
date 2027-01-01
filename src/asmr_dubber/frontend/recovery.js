import { $, state, api, esc, t, flushSaves, startTask } from './session.js';
import { exportDiagnostics } from './batch_preflight.js';

const guides = {
  vc: ['缺少微软 VC++ 运行库', '下载后，在微软安装窗口中选择“安装”或“修复”。', 'vc'],
  media: ['缺少 Windows 媒体功能', '在“可选功能”中搜索并安装“媒体功能包”，然后重启电脑。', 'features'],
  driver: ['找不到 NVIDIA 驱动', '从 NVIDIA 官网下载对应显卡的驱动，安装后再检查。', 'driver'],
  bundled: ['运行文件不完整', '先查看安全软件的隔离记录，再修复运行环境。', 'backend'],
  other_dll: ['缺少 DLL 文件', '在技术详情里查看文件名，再检查安全软件的隔离记录。无法恢复时，请附上诊断包反馈。', 'export'],
  downloaded: ['人声分离模型已下载', '', 'retry'],
  dll: ['Windows 无法加载 DLL', '检查运行环境，查看缺少哪个文件。', 'check'],
  missing: ['缺少模型或运行文件', '安装所选模型后再试。', 'download'],
  module: ['缺少运行依赖', '修复运行环境后再试。', 'backend'],
  incompatible: ['运行库可能不兼容', '检查程序与运行库的版本和位数，必要时修复运行环境。', 'backend'],
  startup: ['运行程序异常退出', '先检查运行环境。若检查通过后仍然闪退，请导出诊断包。', 'check'],
  key: ['识别服务的 API Key 不可用', '在“在线服务”中检查或更新识别服务的密钥。', 'keys'],
  vram: ['显存不足', '关闭占用显存的程序后重试，或换用更小的模型。', 'retry'],
  cuda: ['显卡计算出错', '检查显卡驱动与 CUDA 版本是否兼容，或换用支持 CPU 的识别模型。', 'switch'],
  ram: ['可用内存不足', '关闭占内存的程序后重试。若仍失败，请检查系统的虚拟内存设置。', 'retry'],
  disk: ['磁盘空间不足', '清理缓存或腾出磁盘空间后再试。', 'storage'],
  path: ['文件路径过长', '把程序或音频放到路径较短的文件夹，再重新打开。', 'close'],
  access: ['文件无法读写', '关闭正在使用该文件的程序，检查文件夹的读写权限。', 'retry'],
  audio: ['音频无法读取', '检查源文件能否播放，必要时转成 WAV 再导入。', 'close'],
  silent: ['音轨里没有声音', '播放原文件，确认选中了有声音的音轨。', 'close'],
  speech: ['没有识别到语音', '检查音轨，或在“识别 → 更多”里关闭“跳过无声片段”后重试。', 'asr'],
  timeout: ['识别超时', '尝试缩短音频分块，或在识别参数中增加超时时间。', 'asr'],
  unsupported: ['当前硬件不支持此模型', '换用兼容当前处理器和显卡的模型。', 'switch'],
  language: ['模型不支持这门语言', '选择支持原文语言的识别模型。', 'switch'],
  network: ['无法连接识别服务', '检查网络和服务地址后重试。', 'retry'],
  restart: ['需要重启 Windows', '重启电脑后，重新打开作品再试。', 'close'],
  vc_failed: ['运行库安装未完成', '可从微软官网下载 x64 安装程序，手动安装后再检查。', 'manual'],
  unknown: ['识别失败', '请查看技术详情。反馈问题时，可附上诊断包。', 'export'],
  unresolved: ['未能确定缺少的文件', '请保留 Windows 错误弹窗的截图，反馈时附上诊断包。', 'export'],
  failed: ['检查未通过', '查看技术详情，或导出诊断包。', 'export'],
  repaired: ['运行环境检查通过', '', 'retry'],
  busy: ['正在检查运行环境…', '', ''],
  repairing: ['正在修复运行环境…', '', ''],
  installing: ['正在安装微软 VC++ 运行库…', '请按安装窗口的提示操作。', ''],
  downloading: ['正在下载模型…', '', ''],
  install_failed: ['安装未完成', '检查网络和剩余磁盘空间，在“模型”中继续安装。', 'models'],
  manual_features: ['打开 Windows 可选功能失败', '在 Windows 设置中搜索“可选功能”，添加“媒体功能包”，然后重启。', 'check'],
  separation: ['缺少人声分离模型', '下载人声分离模型，或在“识别 → 更多”中关闭“先分离人声”。', 'separation'],
};
const labels = {
  vc: '安装运行库',
  backend: '立即修复',
  check: '检查运行环境',
  features: '打开可选功能',
  driver: '前往 NVIDIA 官网',
  manual: '从微软下载',
  download: '下载模型',
  separation: '下载模型',
  models: '打开模型页',
  asr: '识别参数',
  keys: '在线服务',
  storage: '管理存储',
  switch: '切换识别模型',
  retry: '重新开始识别',
  export: '导出诊断包',
  close: '知道了',
};
const external = {
  driver: 'https://www.nvidia.com/en-us/drivers/',
  manual: 'https://aka.ms/vc14/vc_redist.x64.exe',
};

const guide = (issue) => guides[issue] || guides.unknown;
export const issueTitle = (issues) => t(guide(issues[0])[0]);
const pending = new Map();
const outcomes = new Map();
const outcomeOf = (task) => {
  const last = outcomes.get(task.id);
  return last?.started === task.started_at ? last : null;
};

export function recoveryButton(task) {
  const issues = outcomeOf(task)?.issues || task.issues;
  const ready = ['repaired', 'downloaded'].includes(issues[0]);
  const label = ready ? (task.kind === 'auto' ? '继续任务' : '重新开始识别') : '查看解决办法';
  const attr = ready ? 'data-recovered data-resume' : 'data-recover';
  return `<span class="grow">${esc(issueTitle(issues))}</span><button type="button" class="btn small" ${attr}="${esc(task.id)}">${t(label)}</button>`;
}

function show(context, issues, detail = '') {
  const modal = $('#recovery');
  const { backend, source } = context;
  const [title, hint, requested] = guide(issues[0]);
  let action = requested;
  const local = Object.hasOwn(state.boot.health_backends, backend);
  if (action === 'separation' && !context.model) action = 'models';
  if (!local && ['vc', 'backend', 'check', 'download'].includes(action)) action = 'models';
  if (!source && ['switch', 'asr'].includes(action)) action = 'models';
  if (!source && action === 'retry') action = 'close';
  const again = action === 'retry' && source?.kind === 'auto';
  const label = again ? '继续任务' : labels[action];
  const more = issues.slice(1).map((id) => issueTitle([id])).join(' · ');
  const button = external[action]
    ? `<a class="btn primary" target="_blank" rel="noopener noreferrer" href="${external[action]}">${t(label)}</a>`
    : `<button class="btn primary" data-fix="${action}">${t(label)}</button>`;
  const check = ['features', 'driver', 'manual'].includes(action) && local;
  modal.innerHTML = `<div class="sheet">
    <header><h2 id="recoveryTitle">${esc(t(title))}</h2></header>
    <div class="body">
      ${hint ? `<p>${esc(t(hint))}</p>` : ''}
      ${action === 'driver' && backend === 'parakeet_nemo' ? `<p><button class="link" data-fix="backend">${t('没有 NVIDIA 显卡？修复为 CPU 版')}</button></p>` : ''}
      ${more ? `<p class="muted">${t('还需要处理')} · ${esc(more)}</p>` : ''}
      ${detail ? `<details class="more"><summary>${t('查看技术详情')}</summary><pre class="log">${esc(t(detail))}</pre>
        ${action !== 'export' && source ? `<button class="link" data-fix="export">${t('导出诊断包')}</button>` : ''}</details>` : ''}
      <p role="alert" class="bad" hidden></p>
    </div>
    <footer>
      ${check ? `<button class="link" data-fix="check">${t('重新检查')}</button>` : ''}
      ${action === 'close' ? '' : `<button class="btn" data-fix="close">${t(action ? '稍后处理' : '在后台运行')}</button>`}
      ${action ? button : ''}
    </footer></div>`;
  modal.onclick = async (event) => {
    const target = event.target.closest('button[data-fix]');
    if (!target || target.disabled) return;
    target.disabled = true;
    try {
      await perform(target.dataset.fix, context, modal);
    } catch (error) {
      const alert = $('[role="alert"]', modal);
      alert.hidden = false;
      alert.textContent = error.message;
    } finally {
      target.disabled = false;
    }
  };
  modal.onkeydown = (event) => event.stopPropagation();
  if (!modal.open) modal.showModal();
}

export function showFailure(task) {
  const context = { backend: task.request.backend, source: task, model: task.request.separation_id };
  const last = outcomeOf(task);
  if (last) return show(context, last.issues, last.message);
  show(context, task.issues, task.error || '');
}

export function showModelFailure(entry) {
  show({ backend: entry.id }, entry.issues, entry.detail);
}

async function perform(action, context, modal) {
  const { backend, source } = context;
  if (action === 'close') return modal.close();
  if (action === 'features') {
    try {
      await api('system/optional-features');
    } catch (error) {
      show(context, ['manual_features'], error.message);
    }
    return;
  }
  if (['keys', 'storage', 'models'].includes(action)) {
    modal.close();
    $('#wizard').classList.remove('on');
    window.dispatchEvent(new CustomEvent('navigate', { detail: { page: 'settings', tab: action } }));
    return;
  }
  if (action === 'switch' || action === 'asr') {
    modal.close();
    window.dispatchEvent(new CustomEvent('set-step', { detail: 1 }));
    const input = $('#project [data-param="asr_backend"][data-scope="proj"]');
    if (action === 'switch') {
      input?.focus();
      input?.showPicker?.();
    } else {
      const more = $('#project [data-param="asr_vad_mode"][data-scope="proj"]')?.closest('details');
      if (more) { more.open = true; $('summary', more).focus(); }
    }
    return;
  }
  if (action === 'export') {
    await exportDiagnostics();
    modal.close();
    return;
  }
  if (action === 'retry') {
    await flushSaves();
    await api('tasks/resume', { identifier: source.id });
    modal.close();
    window.dispatchEvent(new Event('tasks-resumed'));
    return;
  }
  const model = action === 'separation' ? context.model : backend;
  const download = ['separation', 'download'].includes(action);
  const task = download ? await startTask('download', { model }, false)
    : action === 'check' ? await startTask('health', { backend }, false)
    : await startTask('repair', { backend, action }, false);
  pending.set(task.id, { ...context, action, page: state.page });
  show(context, [download ? 'downloading' : action === 'check' ? 'busy' : action === 'vc' ? 'installing' : 'repairing']);
}

export async function recoveryFinished(task) {
  const context = pending.get(task.id);
  pending.delete(task.id);
  const modal = $('#recovery');
  if (!context) {
    if (modal.open) return false;
    if (task.issues?.length && ['download', 'repair'].includes(task.kind)) {
      show({ backend: task.request.model || task.request.backend }, task.issues, task.error);
      return true;
    }
    if ($('.mask.on')) return false;
    if (task.issues?.length && state.page === 'project' && task.request.project === state.project?.manifest) {
      showFailure(task);
      return true;
    }
    if (['health', 'repair'].includes(task.kind) && task.result?.issues?.length && $('#logsView')?.offsetWidth) {
      show({ backend: task.request.backend }, task.result.issues, task.result.message);
      return true;
    }
    return false;
  }
  if (task.status === 'cancelled') {
    modal.close();
    return true;
  }
  const { source, backend, action } = context;
  const current = source && state.tasks.find((item) => item.id === source.id && item.started_at === source.started_at);
  if (task.kind === 'download' && task.status === 'completed' && action !== 'separation') {
    try {
      const check = await startTask('health', { backend }, false);
      pending.set(check.id, { ...context, action: 'check' });
      if (modal.open) show(context, ['busy']);
    } catch (error) {
      show(context, ['failed'], error.message);
    }
    return true;
  }
  const message = task.result?.message || task.error || '';
  let issues = task.result?.issues;
  if (task.status === 'failed') {
    const fallback = action === 'vc' ? 'vc_failed' : action === 'check' ? 'failed' : 'install_failed';
    issues = task.issues?.length ? task.issues : [fallback];
  } else if (action === 'separation') issues = ['downloaded'];
  else if (task.result?.passed) issues = ['repaired'];
  else if (!issues?.length || issues[0] === 'unknown') issues = ['failed'];
  else if (issues[0] === 'startup') issues = ['failed'];
  if (current) {
    for (const id of outcomes.keys()) if (!state.tasks.some((item) => item.id === id)) outcomes.delete(id);
    outcomes.set(current.id, { issues, message, started: current.started_at });
  }
  if (state.page !== context.page || (source && (!current || state.project?.manifest !== source.request.project))) return false;
  show(context, issues, message);
  return true;
}
