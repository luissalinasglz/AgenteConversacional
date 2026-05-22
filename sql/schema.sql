CREATE DATABASE IF NOT EXISTS ecommerce CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE ecommerce;

CREATE TABLE IF NOT EXISTS clientes (
    id_cliente    INT           AUTO_INCREMENT PRIMARY KEY,
    nombre        VARCHAR(100)  NOT NULL,
    email         VARCHAR(150)  UNIQUE NOT NULL,
    ciudad        VARCHAR(80),
    fecha_registro DATETIME     DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS categorias (
    id_categoria  INT          AUTO_INCREMENT PRIMARY KEY,
    nombre        VARCHAR(80)  NOT NULL
);

CREATE TABLE IF NOT EXISTS productos (
    id_producto   INT            AUTO_INCREMENT PRIMARY KEY,
    nombre        VARCHAR(150)   NOT NULL,
    id_categoria  INT,
    precio        DECIMAL(10,2)  NOT NULL,
    stock         INT            NOT NULL DEFAULT 0,
    stock_minimo  INT            NOT NULL DEFAULT 10,
    FOREIGN KEY (id_categoria) REFERENCES categorias(id_categoria)
);

CREATE TABLE IF NOT EXISTS pedidos (
    id_pedido     INT            AUTO_INCREMENT PRIMARY KEY,
    id_cliente    INT            NOT NULL,
    estado        ENUM('pendiente','enviado','entregado','cancelado') DEFAULT 'pendiente',
    fecha_pedido  DATETIME       DEFAULT CURRENT_TIMESTAMP,
    total         DECIMAL(12,2)  NOT NULL,
    FOREIGN KEY (id_cliente) REFERENCES clientes(id_cliente)
);

CREATE TABLE IF NOT EXISTS detalle_pedidos (
    id_detalle    INT            AUTO_INCREMENT PRIMARY KEY,
    id_pedido     INT            NOT NULL,
    id_producto   INT            NOT NULL,
    cantidad      INT            NOT NULL,
    precio_unit   DECIMAL(10,2)  NOT NULL,
    FOREIGN KEY (id_pedido)   REFERENCES pedidos(id_pedido),
    FOREIGN KEY (id_producto) REFERENCES productos(id_producto)
);

CREATE TABLE IF NOT EXISTS auditoria_consultas (
    id_auditoria  INT            AUTO_INCREMENT PRIMARY KEY,
    timestamp     DATETIME       DEFAULT CURRENT_TIMESTAMP,
    pregunta      TEXT           NOT NULL,
    sql_generado  TEXT           NOT NULL,
    filas_devueltas INT          NOT NULL DEFAULT 0,
    usuario       VARCHAR(100)   DEFAULT USER()
);

CREATE TABLE IF NOT EXISTS auditoria_log_input (
    id            INT   AUTO_INCREMENT PRIMARY KEY,
    pregunta      TEXT  NOT NULL,
    sql_generado  TEXT  NOT NULL,
    filas_devueltas INT NOT NULL DEFAULT 0
);

DELIMITER $$
DROP TRIGGER IF EXISTS trg_auditoria_after_insert$$
CREATE TRIGGER trg_auditoria_after_insert
AFTER INSERT ON auditoria_log_input
FOR EACH ROW
BEGIN
    INSERT INTO auditoria_consultas (pregunta, sql_generado, filas_devueltas)
    VALUES (NEW.pregunta, NEW.sql_generado, NEW.filas_devueltas);
END$$
DELIMITER ;

INSERT INTO categorias (nombre) VALUES
    ('Electrónica'),('Ropa'),('Hogar'),('Deportes'),('Libros');

INSERT INTO clientes (nombre, email, ciudad) VALUES
    ('Ana García',     'ana@mail.com',    'Ciudad de México'),
    ('Luis Torres',    'luis@mail.com',   'Guadalajara'),
    ('María López',    'maria@mail.com',  'Monterrey'),
    ('Carlos Ruiz',    'carlos@mail.com', 'Puebla'),
    ('Sofía Martínez', 'sofia@mail.com',  'Ciudad de México'),
    ('Pedro Jiménez',  'pedro@mail.com',  'Tijuana'),
    ('Laura Sánchez',  'laura@mail.com',  'Guadalajara'),
    ('Diego Morales',  'diego@mail.com',  'Monterrey'),
    ('Valentina Cruz', 'vale@mail.com',   'Puebla'),
    ('Roberto Vega',   'rvega@mail.com',  'Ciudad de México');

INSERT INTO productos (nombre, id_categoria, precio, stock, stock_minimo) VALUES
    ('Laptop Pro 15',       1, 18500.00,  5, 10),
    ('Smartphone X12',      1, 9999.00,   3,  8),
    ('Audífonos BT',        1,  799.00,  25, 10),
    ('Camiseta Dry-Fit',    2,  299.00,  50, 20),
    ('Jeans Slim',          2,  650.00,  30, 15),
    ('Cafetera Express',    3, 1299.00,   2, 10),
    ('Sillón Ergonómico',   3, 3200.00,   7, 10),
    ('Pelota Fútbol',       4,  350.00,  40, 15),
    ('Tenis Running',       4, 1150.00,  12, 10),
    ('Python Avanzado',     5,  450.00,  60, 20),
    ('Clean Code',          5,  380.00,  55, 20),
    ('Monitor 27"',         1, 5800.00,   6, 10),
    ('Mochila Táctica',     4,  850.00,   4, 10),
    ('Licuadora Pro',       3,  950.00,   1,  8),
    ('Teclado Mecánico',    1, 1450.00,  20, 10);

INSERT INTO pedidos (id_cliente, estado, fecha_pedido, total) VALUES
    (1,'entregado', '2025-11-15 09:23:00', 19299.00),
    (2,'entregado', '2025-11-20 14:05:00',  9999.00),
    (3,'enviado',   '2025-12-01 11:45:00',  1948.00),
    (4,'pendiente', '2025-12-10 08:30:00',  6550.00),
    (5,'entregado', '2026-01-05 18:15:00', 10798.00),
    (6,'enviado',   '2026-01-22 09:00:00',  3200.00),
    (7,'entregado', '2026-02-14 22:10:00',  1299.00),
    (8,'pendiente', '2026-03-03 14:30:00',  5800.00),
    (9,'entregado', '2026-03-18 11:00:00',  2300.00),
   (10,'cancelado', '2026-04-01 09:45:00',   799.00),
    (1,'pendiente', '2026-04-15 16:20:00', 18500.00),
    (2,'entregado', '2026-04-20 10:10:00',  1450.00),
    (3,'enviado',   '2026-05-02 14:50:00',  5800.00),
    (4,'pendiente', '2026-05-10 08:00:00',  9999.00),
    (5,'entregado', '2026-05-12 21:30:00',  1150.00);

INSERT INTO detalle_pedidos (id_pedido, id_producto, cantidad, precio_unit) VALUES
    (1,1,1,18500.00),(1,3,1,799.00),
    (2,2,1,9999.00),
    (3,4,2,299.00),(3,11,1,380.00),(3,10,1,450.00),(3,8,1,350.00),(3,3,1,170.00),
    (4,5,3,650.00),(4,9,2,1150.00),(4,8,2,350.00),(4,11,1,380.00),(4,10,1,120.00),
    (5,2,1,9999.00),(5,3,1,799.00),
    (6,7,1,3200.00),
    (7,6,1,1299.00),
    (8,12,1,5800.00),
    (9,4,3,299.00),(9,10,1,450.00),(9,11,1,380.00),(9,15,1,220.00),
   (10,3,1,799.00),
   (11,1,1,18500.00),
   (12,15,1,1450.00),
   (13,12,1,5800.00),
   (14,2,1,9999.00),
   (15,9,1,1150.00);
