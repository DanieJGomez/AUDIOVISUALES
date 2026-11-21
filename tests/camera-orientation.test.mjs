import test from 'node:test';
import assert from 'node:assert/strict';
import {
    CAMERA_CONE_HALF_ANGLE,
    cameraConePath,
    cameraZoomHalfAngle,
    normalizeAngle,
} from '../frontend/src/camera-orientation.js';

test('normalizes camera angles to a full turn', () => {
    assert.equal(normalizeAngle(-90), 270);
    assert.equal(normalizeAngle(450), 90);
    assert.equal(normalizeAngle(360), 0);
});

test('builds a symmetric cone around the local forward axis', () => {
    assert.equal(cameraConePath(), 'M0 0 L409.86300112664924 -208.8356298801915 A460 460 0 0 1 409.86300112664924 208.8356298801915 Z');
    assert.match(cameraConePath(100, 45), /^M0 0 L70\.710678.* A100 100 0 0 1 70\.710678.* Z$/);
});

test('keeps the existing cone at Z40 and narrows it as zoom increases', () => {
    assert.ok(Math.abs(cameraZoomHalfAngle(40) - CAMERA_CONE_HALF_ANGLE) < 1e-10);
    assert.ok(cameraZoomHalfAngle(1) > cameraZoomHalfAngle(40));
    assert.ok(cameraZoomHalfAngle(99) < cameraZoomHalfAngle(40));
    assert.equal(cameraZoomHalfAngle(0), cameraZoomHalfAngle(1));
    assert.equal(cameraZoomHalfAngle(100), cameraZoomHalfAngle(99));
});
