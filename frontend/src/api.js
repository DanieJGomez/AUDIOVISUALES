const BASE = import.meta.env.VITE_API_URL || '';
const TOKEN = import.meta.env.VITE_ADMIN_TOKEN || '';
const $ = (id) => document.getElementById(id);

function a24h(hour, minute, period) {
  let value = Number.parseInt(hour, 10) % 12;
  if (period === 'PM') value += 12;
  return `${String(value).padStart(2, '0')}:${String(Number.parseInt(minute, 10) || 0).padStart(2, '0')}`;
}

function de24h(hhmm) {
  const [hour, minute] = hhmm.split(':').map(Number);
  return {
    h: String(hour % 12 || 12).padStart(2, '0'),
    m: String(minute).padStart(2, '0'),
    p: hour >= 12 ? 'PM' : 'AM',
  };
}

async function leerRespuesta(response) {
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.error || `Error de API (${response.status})`);
  }
  return data;
}

export function leerSelectores() {
  return {
    fecha: $('serviceDate').value,
    reunion: $('meeting').value,
    hora_llegada: a24h($('arrivalHour').value, $('arrivalMinute').value, $('arrivalPeriod').value),
    vestimenta: $('dress').value,
    avisos: $('generalNotes').value,
  };
}

export function aplicarSelectores(data) {
  if (!data.existe) return;
  if (data.vestimenta != null) $('dress').value = data.vestimenta;
  if (data.avisos != null) $('generalNotes').value = data.avisos;
  if (data.hora_llegada) {
    const time = de24h(data.hora_llegada);
    $('arrivalHour').value = time.h;
    $('arrivalMinute').value = time.m;
    $('arrivalPeriod').value = time.p;
  }
}

export async function cargarServicio() {
  const { fecha, reunion } = leerSelectores();
  if (!fecha) return null;
  const params = new URLSearchParams({ fecha, reunion });
  return leerRespuesta(await fetch(`${BASE}/api/servicio?${params}`));
}

export async function guardarServicio(asignaciones, tareas) {
  const response = await fetch(`${BASE}/api/servicio`, {
    method: 'PUT',
    headers: {
      'Content-Type': 'application/json',
      'X-Admin-Token': TOKEN,
    },
    body: JSON.stringify({ ...leerSelectores(), asignaciones, tareas }),
  });
  return leerRespuesta(response);
}

export async function vaciarServicio() {
  const { fecha, reunion } = leerSelectores();
  const params = new URLSearchParams({ fecha, reunion });
  return leerRespuesta(await fetch(`${BASE}/api/servicio?${params}`, {
    method: 'DELETE',
    headers: { 'X-Admin-Token': TOKEN },
  }));
}
