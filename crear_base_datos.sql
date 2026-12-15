-- Crea la base de datos y el usuario que usa Django (ver DATABASES en settings.py).
-- IMPORTANTE: antes de ejecutarlo, reemplaza CAMBIA_ESTA_CLAVE (en CREATE USER) por una
-- contraseña propia y escribe esa misma en MYSQL_PASSWORD (archivo .env, ver README).
-- Ejecutar UNA vez como root, desde MySQL Workbench o con:
--   mysql -u root -p < crear_base_datos.sql
-- Las tablas NO se crean aquí: las crea Django con "python manage.py migrate".
-- Funciona igual en MySQL y en MariaDB (utf8mb4_unicode_ci existe en ambos).

CREATE DATABASE IF NOT EXISTS skilly
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'skilly_user'@'localhost' IDENTIFIED BY 'CAMBIA_ESTA_CLAVE';

GRANT ALL PRIVILEGES ON skilly.* TO 'skilly_user'@'localhost';
-- Base temporal que crea y borra "python manage.py test".
GRANT ALL PRIVILEGES ON test_skilly.* TO 'skilly_user'@'localhost';

FLUSH PRIVILEGES;
