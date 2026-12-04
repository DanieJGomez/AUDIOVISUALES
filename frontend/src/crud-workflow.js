export function selectSavedService(service, setDate, setMeeting, navigate) {
  setDate(service.fecha);
  setMeeting(service.reunion);
  return navigate();
}

export function readTaskValues({ text, responsible, done }) {
  return {
    text: text.trim().replace(/\s+/g, ' '),
    assignee: responsible.trim(),
    completed: done,
  };
}

export async function removeTaskAfterConfirmation(text, confirm, remove) {
  const taskText = text.trim();
  if (taskText && !(await confirm(taskText))) return false;
  remove();
  return true;
}

export async function resolvePendingChanges(decision, save, discard) {
  if (decision === 'save') return Boolean(await save());
  if (decision === 'discard') {
    discard();
    return true;
  }
  return false;
}

export async function runConfirmedAction(confirm, action) {
  if (!(await confirm())) return false;
  await action();
  return true;
}

export function unsavedStatus() {
  return 'Cambios sin guardar';
}

export function savedStatus(time) {
  return `Guardado a las ${time}`;
}
