CREATE DATABASE IF NOT EXISTS cmb_audiovisuales
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE cmb_audiovisuales;

CREATE TABLE IF NOT EXISTS servicios (
  id INT AUTO_INCREMENT PRIMARY KEY,
  fecha DATE NOT NULL,
  reunion ENUM('first','second','fasting','worship','vigil') NOT NULL,
  hora_llegada TIME NULL,
  vestimenta VARCHAR(40) NULL,
  avisos TEXT NULL,
  actualizado_en TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uq_servicio (fecha, reunion)
);

-- Una fila por puesto y segmento. Misma persona en ambos segmentos = dos filas.
-- puesto: stage, lyrics, camera1, camera2, photo, mainCamera
CREATE TABLE IF NOT EXISTS asignaciones (
  id INT AUTO_INCREMENT PRIMARY KEY,
  servicio_id INT NOT NULL,
  puesto VARCHAR(60) NOT NULL,
  segmento ENUM('alabanza','predica') NOT NULL,
  persona VARCHAR(100) NOT NULL,
  UNIQUE KEY uq_asig (servicio_id, puesto, segmento),
  FOREIGN KEY (servicio_id) REFERENCES servicios(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS tareas (
  id INT AUTO_INCREMENT PRIMARY KEY,
  servicio_id INT NOT NULL,
  texto VARCHAR(255) NOT NULL,
  responsable VARCHAR(100) NULL,
  hecha TINYINT(1) NOT NULL DEFAULT 0,
  FOREIGN KEY (servicio_id) REFERENCES servicios(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS historial (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  servicio_id INT NULL,
  accion ENUM('guardar','vaciar') NOT NULL,
  -- detalle conserva el snapshot JSON anterior para permitir deshacer.
  detalle JSON NULL,
  creado_en TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);