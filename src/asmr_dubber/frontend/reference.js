import { $, state, api, esc, t, icon, clock, fileName, guard, projectBusy } from './session.js';
import { playClip, playSentence } from './player.js';
import { setReference } from './sentence_ops.js';

let choices = { key: '', recommended: [], selected: '' };

const find = (id) => state.project.sentences.find((s) => s.id === id);
const clones = (project) => state.boot.choices.tts[project.settings.tts_backend]?.reference !== false;

function rowHTML({ id, title, detail, checked, play }) {
  return `<label class="refrow"><input type="radio" name="reference" value="${esc(id)}"${checked ? ' checked' : ''}${projectBusy() ? ' disabled' : ''}><span class="grow clip num" title="${esc(title)}">${esc(title)}</span><span class="muted num">${esc(detail)}</span><button type="button" class="btn quiet icon" data-play-reference="${esc(play)}" aria-label="${t('试听')}">${icon('play')}</button></label>`;
}

function render(project) {
  const external = project.reference_external && project.external_reference_url;
  const chosen = external ? '' : project.settings.tts_reference_sentence_id || choices.selected;
  // The one in use stays listed even when it is not among the recommended three.
  const ids = [...new Set([...(external ? [] : [chosen]), ...choices.recommended])].filter((id) => id && find(id));
  const rows = ids.slice(0, 4).map((id) => {
    const sentence = find(id);
    const seconds = (sentence.end_seconds - sentence.start_seconds).toFixed(1);
    return { at: sentence.start_seconds, html: rowHTML({ id, title: clock(sentence.start_seconds), detail: `${seconds} ${t('秒')}`, checked: id === chosen, play: id }) };
  });
  const own = external
    ? rowHTML({ id: '', title: fileName(project.settings.tts_external_reference_audio), detail: '', checked: true, play: 'external' })
    : '';
  $('#referenceList').innerHTML = own + rows.map((row) => row.html).join('');
}

export function renderReference(project) {
  const box = $('#referenceBox');
  // With several speakers each one has a voice of its own below.
  box.hidden = !clones(project) || !project.sentences.length || (project.speaker_profiles || []).length > 1;
  if (box.hidden) return;
  render(project);
  const key = `${project.manifest}:${project.sentences.length}`;
  if (choices.key === key || projectBusy()) return;
  choices = { key, recommended: [], selected: '' };
  api('projects/references', { project: project.manifest })
    .then((result) => {
      if (choices.key !== key || state.project?.manifest !== project.manifest) return;
      Object.assign(choices, result);
      render(state.project);
    })
    .catch(() => {});
}

export function initializeReference() {
  $('#referenceList').addEventListener(
    'change',
    guard(async (event) => {
      if (event.target.value) await setReference(event.target.value);
    }),
  );
  $('#referenceList').addEventListener(
    'click',
    guard(async (event) => {
      const play = event.target.closest('[data-play-reference]')?.dataset.playReference;
      if (!play) return;
      event.preventDefault();
      if (play === 'external') await playClip(state.project.external_reference_url);
      else await playSentence(find(play), 'source');
    }),
  );
}
