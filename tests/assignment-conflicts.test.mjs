import assert from 'node:assert/strict';
import { test } from 'node:test';
import {
  findAssignmentConflicts,
  findScheduleAssignmentConflicts,
} from '../frontend/src/assignment-conflicts.js';

const roles = [
  { id: 'mainCamera', name: 'Cámara principal' },
  { id: 'camera1', name: 'Cámara 1' },
  { id: 'camera2', name: 'Cámara 2' },
  { id: 'photo', name: 'Fotografía' },
  { id: 'lyrics', name: 'Pantallas y letras' },
  { id: 'stage', name: 'Dirección de escena' },
];

test('permite cambiar de puesto entre alabanza y prédica', () => {
  assert.deepEqual(findAssignmentConflicts({
    alabanza: { camera1: 'Ana' },
    predica: { camera2: ' ana ' },
  }, roles), []);
});

test('detecta la misma persona en dos puestos del mismo segmento', () => {
  assert.deepEqual(findAssignmentConflicts({
    alabanza: { camera1: 'Ana', photo: ' ana  ' },
    predica: {},
  }, roles), [{
    person: 'ana',
    firstRole: 'Cámara 1',
    secondRole: 'Fotografía',
    segment: 'alabanza',
  }]);
});

test('permite compartir stage y lyrics en el mismo segmento', () => {
  assert.deepEqual(findAssignmentConflicts({
    alabanza: { stage: 'Ana', lyrics: ' ana ' },
    predica: {},
  }, roles), []);
});

test('detecta stage y camera1 de la misma persona en el mismo segmento', () => {
  assert.deepEqual(findAssignmentConflicts({
    alabanza: { stage: 'Ana', camera1: ' ana ' },
    predica: {},
  }, roles), [{
    person: 'Ana',
    firstRole: 'Cámara 1',
    secondRole: 'Dirección de escena',
    segment: 'alabanza',
  }]);
});

test('las asignaciones de reuniones distintas no entran en conflicto', () => {
  assert.deepEqual(findScheduleAssignmentConflicts([
    {
      date: '2026-12-03',
      meeting: 'first',
      assignments: { alabanza: { camera1: 'Ana' }, predica: {} },
    },
    {
      date: '2026-12-03',
      meeting: 'second',
      assignments: { alabanza: { photo: 'ana' }, predica: {} },
    },
  ], roles), []);
});

test('no informa conflictos para espacios sin asignar', () => {
  assert.deepEqual(findAssignmentConflicts({
    alabanza: { camera1: '', photo: '  ' },
    predica: {},
  }, roles), []);
});
