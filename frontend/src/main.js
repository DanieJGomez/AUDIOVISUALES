import { MEETINGS, getMeetingLabel } from './meetings.js';
import { findScheduleAssignmentConflicts } from './assignment-conflicts.js';
import { aplicarSelectores, cargarServicio, guardarServicio, vaciarServicio } from './api.js';
import {
    CAMERA_CONE_HALF_ANGLE,
    CAMERA_CONE_RANGE,
    CAMERA_ZOOM_DEFAULT,
    CAMERA_ZOOM_MAX,
    CAMERA_ZOOM_MIN,
    cameraConePath,
    cameraZoomHalfAngle,
    normalizeAngle,
} from './camera-orientation.js';

const roles = [
    {
        id: 'mainCamera',
        name: 'Cámara principal',
        color: '#4386d6',
        marker: 'P'
    },
    {
        id: 'camera1',
        name: 'Cámara 1',
        color: '#e5a13d',
        marker: '1'
    },
    {
        id: 'camera2',
        name: 'Cámara 2',
        color: '#45a581',
        marker: '2'
    },
    {
        id: 'photo',
        name: 'Cámara fotográfica',
        color: '#374151',
        marker: 'F'
    },
    {
        id: 'lyrics',
        name: 'Transmisión, pantallas y letras',
        color: '#d65f76',
        marker: 'L'
    },
    {
        id: 'stage',
        name: 'Dirección de escena',
        color: '#9b72cf',
        marker: 'D',
    }
];

const SEGMENTS = ['alabanza', 'predica'];
const SEGMENT_LABELS = { alabanza: 'Alabanza', predica: 'Prédica' };
const PREDEFINED_PEOPLE = [
    'Juan Pablo', 'Liseth Chiquiza','Lizeth Londoño', 'Dilan', 'Marco',
     'Daniel Gomez','Evelin','Daniel Pineda','David Mateus','Paula',
     'Johana','Samuel Herrera', 'Stiven', 'Maicol', 'Sebastian', 'David Bonilla', 'Laura'
];

function emptyPostAssignments() {
    return Object.fromEntries(roles.map(({ id }) => [id, {
        alabanza: '',
        predica: '',
        samePerson: false,
    }]));
}

function emptyMeetingAssignments() {
    return Object.fromEntries(MEETINGS.map(({ id }) => [id, emptyPostAssignments()]));
}

function cloneAssignments(source) {
    const savedAssignments = source && typeof source === 'object' ? source : {};

    return Object.fromEntries(MEETINGS.map(({ id: meeting }) => {
        const savedMeeting = savedAssignments[meeting] || {};
        const assignments = emptyPostAssignments();

        roles.forEach(({ id }) => {
            const saved = savedMeeting[id];
            if (saved && typeof saved === 'object') {
                assignments[id].alabanza = typeof saved.alabanza === 'string' ? saved.alabanza : '';
                assignments[id].predica = typeof saved.predica === 'string' ? saved.predica : '';
                assignments[id].samePerson = saved.samePerson === true
                    || (Boolean(assignments[id].alabanza)
                        && assignments[id].alabanza === assignments[id].predica);
                if (assignments[id].samePerson) {
                    assignments[id].alabanza = assignments[id].predica;
                }
            } else if (typeof saved === 'string') {
                assignments[id].alabanza = saved;
                assignments[id].predica = saved;
                assignments[id].samePerson = Boolean(saved);
            }
        });

        if (typeof savedMeeting.stageFirst === 'string') {
            assignments.stage.alabanza = savedMeeting.stageFirst;
        }
        if (typeof savedMeeting.stageSermon === 'string') {
            assignments.stage.predica = savedMeeting.stageSermon;
        }
        assignments.stage.samePerson = Boolean(assignments.stage.alabanza)
            && assignments.stage.alabanza === assignments.stage.predica;

        return [meeting, assignments];
    }));
}

let state = {
    assignments: emptyMeetingAssignments(),
    people: [...PREDEFINED_PEOPLE],
    tasks: []
};

const $ = id => document.getElementById(id);
if (!$('serviceDate').value) {
    const today = new Date();
    $('serviceDate').value = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`;
}
let scheduleDirty = false;
let localTestMode = true;
let activeRoute = null;

const arrivalHour = $('arrivalHour');
const arrivalMinute = $('arrivalMinute');

for (let hour = 1; hour <= 12; hour++) {
    const value = String(hour).padStart(2, '0');
    arrivalHour.add(new Option(value, value));
}

for (let minute = 0; minute < 60; minute++) {
    const value = String(minute).padStart(2, '0');
    arrivalMinute.add(new Option(value, value));
}

function setArrivalTime(value) {
    const match = value.match(/^\s*(\d{1,2}):(\d{2})(?:\s*([ap]\.?\s*m\.?))?\s*$/i);

    if (!match) {
        return;
    }

    let hour = Number(match[1]);
    const minute = Number(match[2]);
    let period = match[3] ? match[3].toLowerCase().charAt(0).toUpperCase() + 'M' : '';

    if (minute > 59) {
        return;
    }

    if (period) {
        if (hour < 1 || hour > 12) {
            return;
        }
    } else {
        if (hour > 23) {
            return;
        }

        period = hour < 12 ? 'AM' : 'PM';
        hour = hour % 12 || 12;
    }

    arrivalHour.value = String(hour).padStart(2, '0');
    arrivalMinute.value = String(minute).padStart(2, '0');
    $('arrivalPeriod').value = period;
}

setArrivalTime('07:00');
let currentDressColor = '#244a38';
const exampleDetails = {
    arrival: '07:00 AM',
    dress: $('dress').value,
    dressColor: currentDressColor,
    notes: $('generalNotes').value
};
function meetingKey() {
    return $('meeting').value;
}

function routeKey(route) {
    return `${route.date}/${route.meeting}`;
}

function selectedRoute() {
    return { date: $('serviceDate').value, meeting: meetingKey() };
}

function canEditSchedule() {
    return localTestMode;
}

function currentAssignmentConflicts() {
    const route = activeRoute || selectedRoute();
    return findScheduleAssignmentConflicts([{
        date: route.date,
        meeting: route.meeting,
        assignments: state.assignments?.[route.meeting] || emptyPostAssignments(),
    }], roles);
}

function updateAssignmentConflictStatus(conflicts = currentAssignmentConflicts()) {
    const status = $('assignmentConflictStatus');
    if (conflicts.length) {
        status.textContent = conflicts.map(({ person, firstRole, secondRole, segment, date, meeting }) =>
            `${person}: ${firstRole} y ${secondRole} · ${SEGMENT_LABELS[segment]} · ${date} · ${getMeetingLabel(meeting)}`
        ).join(' | ');
        status.classList.add('is-error');
        return;
    }
    const route = activeRoute || selectedRoute();
    status.textContent = `Sin conflictos detectados · ${route.date} · ${getMeetingLabel(route.meeting)}.`;
    status.classList.remove('is-error');
}

function updateEditorControls() {
    const enabled = canEditSchedule();
    const conflicts = currentAssignmentConflicts();
    updateAssignmentConflictStatus(conflicts);
    document.body.classList.toggle('public-view', !localTestMode);
    [
        'arrivalHour', 'arrivalMinute', 'arrivalPeriod', 'dress',
        'generalNotes', 'saveBtn', 'resetBtn', 'extraTask', 'extraTaskAssignee', 'addTask'
    ].forEach((id) => { $(id).disabled = !enabled; });
    $('saveBtn').disabled = !enabled || conflicts.length > 0;
    document.querySelectorAll('#tasks input').forEach((input) => { input.disabled = !enabled; });
    $('publishScheduleBtn').classList.add('hidden');
    $('publishScheduleBtn').disabled = true;
    $('saveBtn').textContent = enabled ? 'Guardar programación' : 'Revisa las asignaciones';
}

function scheduleRecord(route = selectedRoute()) {
    const currentAssignments = state.assignments?.[route.meeting] || {};
    const assignments = Object.fromEntries(roles.map(({ id }) => [
        id,
        { ...(currentAssignments[id] || { alabanza: '', predica: '', samePerson: false }) },
    ]));
    const tasks = Array.from(document.querySelectorAll('#tasks .task')).map((item) => ({
        text: item.querySelector('[data-task-text]')?.textContent.trim().replace(/\s+/g, ' ') || '',
        completed: Boolean(item.querySelector('input')?.checked),
        assignee: item.querySelector('[data-task-assignee]')?.textContent.replace(/^Responsable:\s*/, '').trim() || ''
    })).filter((item) => item.text);

    return {
        assignments,
        tasks,
        arrival: `${arrivalHour.value}:${arrivalMinute.value} ${$('arrivalPeriod').value}`,
        dress: $('dress').value,
        dressColor: currentDressColor,
        notes: $('generalNotes').value
    };
}

function createTaskElement(task) {
    if (!task || typeof task.text !== 'string') return null;
    const label = document.createElement('label');
    label.className = 'task';
    const checkbox = document.createElement('input');
    checkbox.type = 'checkbox';
    checkbox.checked = task.completed === true;
    checkbox.disabled = !canEditSchedule();
    checkbox.addEventListener('change', markScheduleDirty);
    const detail = document.createElement('span');
    const text = document.createElement('span');
    text.dataset.taskText = 'true';
    text.textContent = task.text;
    detail.append(text);
    if (typeof task.assignee === 'string' && task.assignee.trim()) {
        const assignee = document.createElement('small');
        assignee.className = 'sub task-assignee';
        assignee.dataset.taskAssignee = 'true';
        assignee.textContent = `Responsable: ${task.assignee.trim()}`;
        detail.append(document.createElement('br'), assignee);
    }
    label.append(checkbox, detail);
    return label;
}

function renderTasks(tasks) {
    if (!Array.isArray(tasks)) return;
    const list = $('tasks');
    list.replaceChildren();
    tasks.forEach((task) => {
        const element = createTaskElement(task);
        if (element) list.append(element);
    });
}

function refreshTaskAssigneeOptions() {
    const select = $('extraTaskAssignee');
    if (!select) return;
    const current = select.value;
    select.replaceChildren(new Option('Sin responsable', ''));
    const people = [...new Set([...state.people, current].filter(Boolean))];
    people.forEach((person) => select.add(new Option(person, person)));
    select.value = current;
}

function updateSaveStatus(message) {
    $('saveStatus').textContent = message;
}

function markScheduleDirty() {
    if (!canEditSchedule()) return;
    scheduleDirty = true;
    updateSaveStatus('Cambios sin guardar.');
}

function apiScheduleRecord(data) {
    const assignments = emptyPostAssignments();
    for (const assignment of data.asignaciones || []) {
        const puesto = assignment.puesto === 'stageFirst' || assignment.puesto === 'stageSermon'
            ? 'stage'
            : assignment.puesto;
        const segmento = assignment.puesto === 'stageFirst'
            ? 'alabanza'
            : assignment.puesto === 'stageSermon'
                ? 'predica'
                : assignment.segmento;
        if (
            roles.some(({ id }) => id === puesto)
            && SEGMENTS.includes(segmento)
            && typeof assignment.persona === 'string'
        ) {
            assignments[puesto][segmento] = assignment.persona;
        }
    }
    roles.forEach(({ id }) => {
        assignments[id].samePerson = Boolean(assignments[id].alabanza)
            && assignments[id].alabanza === assignments[id].predica;
    });
    return {
        assignments,
        tasks: (data.tareas || []).map((task) => ({
            text: task.texto,
            assignee: task.responsable || '',
            completed: task.hecha === true,
        })),
    };
}

function resetServiceFields() {
    setArrivalTime(exampleDetails.arrival);
    $('dress').value = exampleDetails.dress;
    currentDressColor = exampleDetails.dressColor;
    $('generalNotes').value = exampleDetails.notes;
}

async function recargar(route = selectedRoute()) {
    try {
        const data = await cargarServicio();
        if (!data || routeKey(selectedRoute()) !== routeKey(route)) return;

        resetServiceFields();
        if (data.existe) aplicarSelectores(data);
        const record = data.existe
            ? apiScheduleRecord(data)
            : { assignments: emptyPostAssignments(), tasks: [] };
        state.people = [...PREDEFINED_PEOPLE];
        state.assignments = { ...state.assignments, [route.meeting]: record.assignments };
        state.tasks = record.tasks;
        scheduleDirty = false;
        renderTasks(state.tasks);
        renderAssignments();
        renderMap();
        updateEditorControls();
        updateSaveStatus(data.existe ? 'Programación cargada desde la API.' : 'No hay programación guardada para esta reunión.');
        $('cloudStatus').textContent = 'Conectado a la API compartida.';
    } catch (error) {
        updateSaveStatus(`No se pudo cargar la programación: ${error.message}`);
        $('cloudStatus').textContent = 'No se pudo conectar a la API.';
    }
}

async function guardarProgramacion() {
    const conflicts = currentAssignmentConflicts();
    updateAssignmentConflictStatus(conflicts);
    if (conflicts.length) {
        const messages = conflicts.map(({ person, firstRole, secondRole, segment }) =>
            `${person}: ${firstRole} y ${secondRole} · ${SEGMENT_LABELS[segment]}`
        );
        alert(`Hay asignaciones incompatibles:\n${messages.join('\n')}\n\nAlabanza y prédica pueden tener responsables distintos si son segmentos diferentes.`);
        updateSaveStatus('No se guardó: corrige primero los conflictos indicados.');
        return false;
    }

    const record = scheduleRecord();
    const asignaciones = roles.flatMap(({ id }) => SEGMENTS.flatMap((segmento) => {
        const persona = record.assignments[id][segmento];
        return persona ? [{ puesto: id, segmento, persona }] : [];
    }));
    const tareas = record.tasks.map((task) => ({
        texto: task.text,
        responsable: task.assignee || null,
        hecha: task.completed,
    }));

    try {
        await guardarServicio(asignaciones, tareas);
        scheduleDirty = false;
        updateSaveStatus('Programación guardada en la API.');
        $('cloudStatus').textContent = 'Cambios guardados en la API compartida.';
        return true;
    } catch (error) {
        updateSaveStatus(`No se pudo guardar la programación: ${error.message}`);
        return false;
    }
}

function restoreRoute(route) {
    $('serviceDate').value = route.date;
    $('meeting').value = route.meeting;
}

async function changeScheduleRoute() {
    const nextRoute = selectedRoute();
    if (activeRoute && routeKey(nextRoute) === routeKey(activeRoute)) return;

    if (scheduleDirty) {
        if (!confirm('Hay cambios sin guardar. ¿Guardar la programación antes de cambiar?')) {
            restoreRoute(activeRoute);
            return;
        }
        restoreRoute(activeRoute);
        const saved = await guardarProgramacion();
        restoreRoute(nextRoute);
        if (!saved) {
            restoreRoute(activeRoute);
            return;
        }
    }

    scheduleDirty = false;
    activeRoute = nextRoute;
    await recargar(activeRoute);
}

function assignmentsFor(key) {
    if (!state.assignments || typeof state.assignments !== 'object') {
        state.assignments = emptyMeetingAssignments();
    }
    if (!state.assignments[key] || typeof state.assignments[key] !== 'object') {
        state.assignments[key] = emptyPostAssignments();
    }
    roles.forEach(({ id }) => {
        const assignment = state.assignments[key][id];
        if (!assignment || typeof assignment !== 'object') {
            state.assignments[key][id] = { alabanza: '', predica: '', samePerson: false };
        } else {
            SEGMENTS.forEach((segment) => {
                if (typeof assignment[segment] !== 'string') assignment[segment] = '';
            });
            assignment.samePerson = assignment.samePerson === true;
        }
    });

    return state.assignments[key];
}

function renderAssignments() {
    const assignments = assignmentsFor(meetingKey());
    const container = $('assignments');
    container.replaceChildren();

    roles.forEach((role) => {
        const wrap = document.createElement('div');
        wrap.className = 'assign';

        const dot = document.createElement('span');
        dot.className = 'dot';
        dot.style.background = role.color;

        const name = document.createElement('span');
        name.className = 'role';
        name.textContent = role.name;

        const controls = document.createElement('div');
        controls.className = 'assignment-controls';
        const selectors = {};
        SEGMENTS.forEach((segment) => {
            const field = document.createElement('label');
            field.className = 'assignment-segment';
            const label = document.createElement('span');
            label.textContent = SEGMENT_LABELS[segment];

            const select = document.createElement('select');
            select.setAttribute('aria-label', `${role.name} · ${SEGMENT_LABELS[segment]}`);
            const currentAssignments = assignments[role.id];
            const currentAssignment = currentAssignments[segment];
            const roster = [...new Set([
                ...state.people,
                currentAssignments.alabanza,
                currentAssignments.predica,
            ].filter(Boolean))];
            ['', ...roster].forEach((person) => {
                select.add(new Option(person || 'Sin asignar', person));
            });
            select.value = currentAssignment;
            select.disabled = !canEditSchedule();
            selectors[segment] = select;
            field.append(label, select);
            controls.appendChild(field);

            select.addEventListener('change', () => {
                if (!canEditSchedule()) return;
                const assignment = assignments[role.id];
                assignment[segment] = select.value;
                if (assignment.samePerson) {
                    const otherSegment = segment === 'alabanza' ? 'predica' : 'alabanza';
                    assignment[otherSegment] = select.value;
                    selectors[otherSegment].value = select.value;
                }
                renderMap();
                markScheduleDirty();
                updateEditorControls();
            });
        });

        const samePersonLabel = document.createElement('label');
        samePersonLabel.className = 'assignment-same';
        const samePerson = document.createElement('input');
        samePerson.type = 'checkbox';
        samePerson.checked = assignments[role.id].samePerson;
        samePerson.disabled = !canEditSchedule();
        samePerson.setAttribute('aria-label', `Misma persona en todo el servicio: ${role.name}`);
        const samePersonText = document.createElement('span');
        samePersonText.textContent = 'Misma persona en todo el servicio';
        samePersonLabel.append(samePerson, samePersonText);
        controls.appendChild(samePersonLabel);

        samePerson.addEventListener('change', () => {
            if (!canEditSchedule()) return;
            const assignment = assignments[role.id];
            assignment.samePerson = samePerson.checked;
            if (assignment.samePerson) {
                assignment.alabanza = assignment.predica;
                selectors.alabanza.value = assignment.predica;
            }
            renderMap();
            markScheduleDirty();
            updateEditorControls();
        });

        wrap.append(dot, name, controls);
        container.appendChild(wrap);
    });
    refreshTaskAssigneeOptions();
}
const NS = 'http://www.w3.org/2000/svg';
let selectedPost = 'mainCamera';
let mapBuilt = false;
const cameraOrientations = { mainCamera: -90, camera1: -150, camera2: -30 };
const cameraZooms = { camera1: CAMERA_ZOOM_DEFAULT, camera2: CAMERA_ZOOM_DEFAULT };
const cameraIds = new Set(Object.keys(cameraOrientations));

const posts = [
    {
        id: 'stage',
        roles: ['stage'],
        x: 424,
        y: 150,
        R: 46,
        r: 30,
        lx: 250,
        color: '#9b72cf',
        k: 'D',
        t: ['Dirección', 'de escena'],
        side: 'left'
    },
    {
        id: 'lyrics',
        roles: ['lyrics'],
        x: 424,
        y: 250,
        R: 46,
        r: 30,
        lx: 250,
        color: '#d65f76',
        k: 'L',
        t: ['Transmisión,', 'pantallas y', 'letras'],
        side: 'left'
    },
    {
        id: 'camera2',
        roles: ['camera2'],
        x: 500,
        y: 552,
        color: '#45a581',
        k: 'cam',
        b: '2',
        t: ['Cámara 2'],
        side: 'left'
    },
    {
        id: 'camera1',
        roles: ['camera1'],
        x: 1535,
        y: 490,
        color: '#e5a13d',
        k: 'cam',
        b: '1',
        t: ['Cámara 1'],
        side: 'below'
    },
    {
        id: 'photo',
        roles: ['photo'],
        x: 430,
        y: 1215,
        color: '#374151',
        k: 'photo',
        b: 'F',
        t: ['Cámara fotográfica'],
        side: 'below'
    },
    {
        id: 'mainCamera',
        roles: ['mainCamera'],
        x: 1130,
        y: 1430,
        color: '#4386d6',
        k: 'cam',
        b: 'P',
        t: ['Cámara principal'],
        side: 'above'
    }
];

function el(n, a, txt) {
    const e = document.createElementNS(NS, n);

    for (const k in a) {
        e.setAttribute(k, a[k]);
    }

    if (txt != null) {
        e.textContent = txt;
    }

    return e;
}

function postNames(p) {
    const assignments = assignmentsFor(meetingKey());
    return p.roles.map((id) => SEGMENTS.map((segment) =>
        `${SEGMENT_LABELS[segment]}: ${assignments[id][segment] || 'Sin asignar'}`
    ).join(' · ')).join(' · ');
}

function updateCameraCone(p) {
    if (!p.cone) return;
    const zoom = cameraZooms[p.id];
    const halfAngle = zoom === undefined ? CAMERA_CONE_HALF_ANGLE : cameraZoomHalfAngle(zoom);
    p.cone.setAttribute('transform', `translate(${p.x} ${p.y}) rotate(${cameraOrientations[p.id]})`);
    p.cone.firstElementChild.setAttribute('d', cameraConePath(CAMERA_CONE_RANGE, halfAngle));
}

function buildMap() {
    const coneLayer = el('g', { id: 'cameraCones', 'aria-hidden': 'true' });
    $('churchMap').insertBefore(coneLayer, $('posts'));
    posts.forEach(p => {
        const g = el('g', {
            class: 'post',
            tabindex: 0,
            role: 'button',
            'aria-label': p.t.join(' ')
        });

        g.appendChild(el('circle', {
            class: 'halo',
            cx: p.x,
            cy: p.y,
            r: p.R || 62,
            fill: p.color,
            'fill-opacity': .15,
            stroke: p.color
        }));

        if (cameraIds.has(p.id)) {
            const cone = el('g', { class: 'camera-cone', transform: `translate(${p.x} ${p.y}) rotate(${cameraOrientations[p.id]})` });
            const zoom = cameraZooms[p.id];
            const halfAngle = zoom === undefined ? CAMERA_CONE_HALF_ANGLE : cameraZoomHalfAngle(zoom);
            cone.appendChild(el('path', { d: cameraConePath(CAMERA_CONE_RANGE, halfAngle), fill: p.color, 'fill-opacity': '.16', stroke: p.color, 'stroke-opacity': '.65', 'stroke-width': 5 }));
            coneLayer.appendChild(cone);
            p.cone = cone;
        }
        g.appendChild(el('circle', {
            cx: p.x,
            cy: p.y,
            r: p.r || 38,
            fill: p.color
        }));

        const gl = el('g', {
            transform: 'translate(' + p.x + ' ' + p.y + ')',
            fill: '#fff'
        });

        if (p.k === 'cam') {
            gl.innerHTML = '<rect x="-20" y="-11" width="26" height="22" rx="4"/><path d="M9-4L21-11V11L9 4Z"/>';
        } else if (p.k === 'photo') {
            gl.innerHTML = '<rect x="-19" y="-9" width="38" height="24" rx="4"/><rect x="-8" y="-15" width="16" height="7" rx="2"/><circle cy="3" r="7" fill="' + p.color + '"/>';
        } else if (p.k === 'D') {
            [-19, 1].forEach(x => gl.appendChild(el('rect', {
                x,
                y: -17,
                width: 18,
                height: 15,
                rx: 1
            })));

            [-19, -9, 1, 11].forEach(x => gl.appendChild(el('rect', {
                x,
                y: 1,
                width: 8,
                height: 16,
                rx: 1
            })));
        } else if (p.k === 'L') {
            gl.appendChild(el('rect', {
                x: -20,
                y: -15,
                width: 40,
                height: 28,
                rx: 3
            }));
            gl.appendChild(el('rect', {
                x: -16,
                y: -11,
                width: 32,
                height: 20,
                rx: 1,
                fill: p.color
            }));
            gl.appendChild(el('path', {
                d: 'M-3 13V17H-10V20H10V17H3V13Z'
            }));
        } else {
            gl.appendChild(el('text', {
                'text-anchor': 'middle',
                y: p.r ? 11 : 13,
                'font-size': p.r ? 32 : 38,
                'font-weight': 800,
                'font-family': 'system-ui,sans-serif'
            }, p.k));
        }

        g.appendChild(gl);

        if (p.b) {
            g.appendChild(el('circle', {
                cx: p.x + 32,
                cy: p.y - 32,
                r: 18,
                fill: '#fff',
                stroke: p.color,
                'stroke-width': 4
            }));
            g.appendChild(el('text', {
                x: p.x + 32,
                y: p.y - 24,
                'text-anchor': 'middle',
                'font-size': 24,
                'font-weight': 800,
                fill: p.color,
                'font-family': 'system-ui,sans-serif'
            }, p.b));
        }

        const L = p.t.length;
        const lh = 34;
        const R = p.R || 62;
        const an = p.side === 'left' ? 'end' : 'middle';
        const lx = p.lx || (p.side === 'left' ? p.x - R - 16 : p.x);
        const y0 = p.side === 'left'
            ? p.y - L * lh / 2 + 26
            : p.side === 'below'
                ? p.y + R + 34
                : p.y - R - 14 - (L - 1) * lh;

        p.t.forEach((t, i) => g.appendChild(el('text', {
            class: 'lbl',
            x: lx,
            y: y0 + i * lh,
            'text-anchor': an,
            'font-size': 26,
            'font-weight': 700,
            fill: '#33423a'
        }, t)));

        g.addEventListener('click', () => {
            selectedPost = p.id;
            renderMap();
        });
        g.addEventListener('keydown', e => {
            if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault();
                selectedPost = p.id;
                renderMap();
            }
        });

        p.el = g;
        $('posts').appendChild(g);
    });
}

function renderMap() {
    if (!mapBuilt) {
        buildMap();
        mapBuilt = true;
    }

    posts.forEach(p => {
        p.el.classList.toggle('selected', p.id === selectedPost);
        updateCameraCone(p);
    });

    const legend = $('maplegend');
    legend.replaceChildren();
    posts.forEach((post) => {
        const item = document.createElement('span');
        item.className = 'legenditem';
        const dot = document.createElement('i');
        dot.className = 'dot';
        dot.style.background = post.color;
        const label = document.createElement('span');
        label.textContent = `${post.t.join(' ')} · ${postNames(post)}`;
        item.append(dot, label);
        legend.appendChild(item);
    });
    [
        { label: 'Altar', className: 'sw', background: '#cfe3f9', border: '2px solid #3b78bf' },
        { label: 'Columnas', className: 'sw', background: '#1f2a24' },
        { label: 'Sillas', className: 'sw', border: '2px dashed #6f8077' },
    ].forEach(({ label, className, background, border }) => {
        const item = document.createElement('span');
        item.className = 'legenditem';
        const swatch = document.createElement('i');
        swatch.className = className;
        if (background) swatch.style.background = background;
        if (border) swatch.style.border = border;
        item.append(swatch, document.createTextNode(label));
        legend.appendChild(item);
    });
    showMarkerDetail();
}

function showMarkerDetail() {
    const p = posts.find(x => x.id === selectedPost) || posts[0];
    const assignments = assignmentsFor(meetingKey());
    const b = $('markerDetail');
    b.innerHTML = '';

    const h = document.createElement('h3');
    h.textContent = p.t.join(' ');
    b.appendChild(h);

    p.roles.forEach(id => {
        const r = roles.find(x => x.id === id);
        SEGMENTS.forEach((segment) => {
            const detail = document.createElement('p');
            detail.textContent = `${r.name} · ${SEGMENT_LABELS[segment]}: ${assignments[id][segment] || 'Sin asignar'}`;
            b.appendChild(detail);
        });
    });

    if (cameraIds.has(p.id)) {
        const controls = document.createElement('div');
        controls.className = 'camera-orientation';
        const label = document.createElement('label');
        const input = document.createElement('input');
        const value = document.createElement('output');
        input.type = 'range';
        input.min = '-180';
        input.max = '180';
        input.step = '5';
        input.value = cameraOrientations[p.id] > 180 ? cameraOrientations[p.id] - 360 : cameraOrientations[p.id];
        input.setAttribute('aria-label', `Orientación de ${p.t.join(' ')}`);
        label.textContent = 'Orientación aproximada';
        value.textContent = `${input.value}°`;
        input.addEventListener('input', () => {
            cameraOrientations[p.id] = normalizeAngle(input.value);
            value.textContent = `${input.value}°`;
            if (p.cone) p.cone.setAttribute('transform', `translate(${p.x} ${p.y}) rotate(${input.value})`);
        });
        controls.append(label, input, value);
        const hint = document.createElement('p');
        hint.className = 'camera-hint';
        hint.textContent = 'Cono esquemático; posición, alcance y ángulo deben calibrarse con el plano real.';
        controls.appendChild(hint);
        b.appendChild(controls);
    }

    if (p.id === 'camera1' || p.id === 'camera2') {
        const controls = document.createElement('div');
        controls.className = 'camera-zoom';
        const label = document.createElement('label');
        const input = document.createElement('input');
        const value = document.createElement('output');
        const hint = document.createElement('p');
        input.type = 'range';
        input.min = String(CAMERA_ZOOM_MIN);
        input.max = String(CAMERA_ZOOM_MAX);
        input.step = '1';
        input.value = String(cameraZooms[p.id]);
        input.setAttribute('aria-label', `Zoom de ${p.t.join(' ')}`);
        label.textContent = 'Zoom';
        value.textContent = `Z${input.value}`;
        input.addEventListener('input', () => {
            cameraZooms[p.id] = Number(input.value);
            value.textContent = `Z${input.value}`;
            updateCameraCone(p);
        });
        hint.className = 'camera-hint';
        hint.textContent = 'Z1: toma más abierta · Z99: toma más cerrada.';
        controls.append(label, input, value, hint);
        b.appendChild(controls);
    }

    const q = document.createElement('p');
    q.textContent = 'Reunión: ' + getMeetingLabel(meetingKey());
    b.appendChild(q);
}

let zoom = innerWidth < 760 ? 2.2 : 1;

function applyZoom() {
    $('churchMap').style.width = (zoom * 100) + '%';
}

$('zoomIn').onclick = () => {
    zoom = Math.min(4, zoom * 1.25);
    applyZoom();
};
$('zoomOut').onclick = () => {
    zoom = Math.max(1, zoom / 1.25);
    applyZoom();
};
$('zoomFit').onclick = () => {
    zoom = 1;
    applyZoom();
};
applyZoom();

document.querySelectorAll('.tab').forEach(btn => btn.addEventListener('click', () => {
    document.querySelectorAll('.tab').forEach(b => b.classList.toggle('active', b === btn));
    document.querySelectorAll('.tabpage').forEach(s => s.classList.toggle('hidden', s.id !== btn.dataset.tab));

    if (btn.dataset.tab === 'mapview') {
        renderMap();
    }
}));

$('meeting').addEventListener('change', () => {
    changeScheduleRoute();
});
$('serviceDate').addEventListener('change', changeScheduleRoute);

function setServiceDate(date) {
    $('serviceDate').value = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
    changeScheduleRoute();
}

$('previousDayBtn').addEventListener('click', () => {
    const [year, month, day] = $('serviceDate').value.split('-').map(Number);
    setServiceDate(new Date(year, month - 1, day - 1));
});
$('nextDayBtn').addEventListener('click', () => {
    const [year, month, day] = $('serviceDate').value.split('-').map(Number);
    setServiceDate(new Date(year, month - 1, day + 1));
});
$('todayBtn').addEventListener('click', () => setServiceDate(new Date()));

['arrivalHour', 'arrivalMinute', 'arrivalPeriod', 'dress', 'generalNotes']
    .forEach((id) => $(id).addEventListener('change', markScheduleDirty));
$('generalNotes').addEventListener('input', markScheduleDirty);

$('saveBtn').addEventListener('click', guardarProgramacion);

$('resetBtn').addEventListener('click', async () => {
    if (!confirm('¿Vaciar la programación guardada de esta reunión?')) return;
    try {
        await vaciarServicio();
        await recargar();
        scheduleDirty = false;
        updateSaveStatus('Programación vaciada.');
    } catch (error) {
        updateSaveStatus(`No se pudo vaciar la programación: ${error.message}`);
    }
});

$('addTask').addEventListener('click', () => {
    const text = $('extraTask').value.trim();
    if (!text) return;
    const task = createTaskElement({
        text,
        completed: false,
        assignee: $('extraTaskAssignee').value,
    });
    if (task) $('tasks').append(task);
    $('extraTask').value = '';
    $('extraTaskAssignee').value = '';
    markScheduleDirty();
});

try {
    const saved = localStorage.getItem('cmbAvPrototype');

    if (saved) {
        const d = JSON.parse(saved);

        if (d.state && typeof d.state === 'object') {
            state = {
                ...d.state,
                assignments: cloneAssignments(d.state.assignments),
                people: [...PREDEFINED_PEOPLE],
                tasks: Array.isArray(d.state.tasks) ? d.state.tasks : []
            };
        }
        if (d.arrival) setArrivalTime(d.arrival);
        if (d.dress) $('dress').value = d.dress;
        if (d.dressColor) currentDressColor = d.dressColor;
        if (d.notes) $('generalNotes').value = d.notes;

        $('saveStatus').textContent = 'Se cargaron los últimos datos guardados en este navegador.';
    }
} catch (error) {
    console.warn('No se pudo recuperar el borrador local anterior:', error);
}

renderTasks(state.tasks);
renderAssignments();
renderMap();
document.querySelectorAll('#tasks input').forEach((input) => {
    input.disabled = !canEditSchedule();
    input.addEventListener('change', markScheduleDirty);
});
activeRoute = selectedRoute();
updateEditorControls();
void recargar(activeRoute);
