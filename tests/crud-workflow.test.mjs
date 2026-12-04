import assert from 'node:assert/strict';
import { test } from 'node:test';
import {
  readTaskValues,
  removeTaskAfterConfirmation,
  resolvePendingChanges,
  runConfirmedAction,
  savedStatus,
  selectSavedService,
  unsavedStatus,
} from '../frontend/src/crud-workflow.js';

test('loads a saved program by selecting its date and meeting', () => {
  const selection = {};
  let navigated = false;
  const result = selectSavedService(
    { fecha: '2026-12-06', reunion: 'first' },
    (date) => { selection.date = date; },
    (meeting) => { selection.meeting = meeting; },
    () => { navigated = true; },
  );

  assert.deepEqual(selection, { date: '2026-12-06', meeting: 'first' });
  assert.equal(navigated, true);
  assert.equal(result, undefined);
});

test('serializes edited task text, responsible person, and completion', () => {
  assert.deepEqual(readTaskValues({
    text: '  Revisar   cámara ',
    responsible: ' Ana ',
    done: true,
  }), {
    text: 'Revisar cámara',
    assignee: 'Ana',
    completed: true,
  });
});

test('removing an empty task skips confirmation', async () => {
  let confirmed = false;
  let removed = false;
  await removeTaskAfterConfirmation('  ', async () => {
    confirmed = true;
    return false;
  }, () => { removed = true; });

  assert.equal(confirmed, false);
  assert.equal(removed, true);
});

test('cancelled task removal leaves the task in place', async () => {
  let removed = false;
  const result = await removeTaskAfterConfirmation('Tarea', async () => false, () => {
    removed = true;
  });

  assert.equal(result, false);
  assert.equal(removed, false);
});

test('confirmed task removal removes the task', async () => {
  let removed = false;
  const result = await removeTaskAfterConfirmation('Tarea', async () => true, () => {
    removed = true;
  });

  assert.equal(result, true);
  assert.equal(removed, true);
});

test('shows dirty and saved indicators with the save time', () => {
  assert.equal(unsavedStatus(), 'Cambios sin guardar');
  assert.equal(savedStatus('14:45'), 'Guardado a las 14:45');
});

test('pending route changes can save, discard, or cancel', async () => {
  const saved = [];
  let discarded = false;
  assert.equal(await resolvePendingChanges(
    'save',
    async () => { saved.push(true); return true; },
    () => { discarded = true; },
  ), true);
  assert.equal(saved.length, 1);
  assert.equal(discarded, false);

  assert.equal(await resolvePendingChanges(
    'discard',
    async () => true,
    () => { discarded = true; },
  ), true);
  assert.equal(discarded, true);

  assert.equal(await resolvePendingChanges('cancel', async () => true, () => {}), false);
});

test('delete confirmation cancellation prevents the API action', async () => {
  let deleted = false;
  const result = await runConfirmedAction(async () => false, async () => {
    deleted = true;
  });

  assert.equal(result, false);
  assert.equal(deleted, false);
});

test('accepted delete confirmation runs the API action', async () => {
  let deleted = false;
  const result = await runConfirmedAction(async () => true, async () => {
    deleted = true;
  });

  assert.equal(result, true);
  assert.equal(deleted, true);
});
