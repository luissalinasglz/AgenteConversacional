import os
import re
import sys
import time
from typing import Optional

import mysql.connector
from tabulate import tabulate
from dotenv import load_dotenv

load_dotenv()


SCHEMA_DDL = """
-- Base de datos: ecommerce
-- Tablas disponibles:

CREATE TABLE clientes (
    id_cliente     INT AUTO_INCREMENT PRIMARY KEY,
    nombre         VARCHAR(100),
    email          VARCHAR(150),
    ciudad         VARCHAR(80),
    fecha_registro DATETIME DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE categorias (
    id_categoria INT AUTO_INCREMENT PRIMARY KEY,
    nombre       VARCHAR(80)
);

CREATE TABLE productos (
    id_producto  INT AUTO_INCREMENT PRIMARY KEY,
    nombre       VARCHAR(150),
    id_categoria INT REFERENCES categorias(id_categoria),
    precio       DECIMAL(10,2),
    stock        INT,
    stock_minimo INT
);

CREATE TABLE pedidos (
    id_pedido    INT AUTO_INCREMENT PRIMARY KEY,
    id_cliente   INT REFERENCES clientes(id_cliente),
    estado       ENUM('pendiente','enviado','entregado','cancelado'),
    fecha_pedido DATETIME DEFAULT CURRENT_TIMESTAMP,
    total        DECIMAL(12,2)
);

CREATE TABLE detalle_pedidos (
    id_detalle  INT AUTO_INCREMENT PRIMARY KEY,
    id_pedido   INT REFERENCES pedidos(id_pedido),
    id_producto INT REFERENCES productos(id_producto),
    cantidad    INT,
    precio_unit DECIMAL(10,2)
);

CREATE TABLE auditoria_consultas (
    id_auditoria    INT AUTO_INCREMENT PRIMARY KEY,
    timestamp       DATETIME DEFAULT CURRENT_TIMESTAMP,
    pregunta        TEXT,
    sql_generado    TEXT,
    filas_devueltas INT,
    usuario         VARCHAR(100)
);
"""


FEW_SHOT = """
Ejemplos de pregunta → SQL:

P: ¿Cuántos clientes tenemos en total?
SQL: SELECT COUNT(*) AS total_clientes FROM clientes;

P: ¿Cuáles son los 5 productos más caros?
SQL: SELECT nombre, precio FROM productos ORDER BY precio DESC LIMIT 5;

P: ¿Qué pedidos están pendientes este mes?
SQL: SELECT p.id_pedido, c.nombre, p.total, p.fecha_pedido
     FROM pedidos p
     JOIN clientes c ON p.id_cliente = c.id_cliente
     WHERE p.estado = 'pendiente'
       AND MONTH(p.fecha_pedido) = MONTH(CURDATE())
       AND YEAR(p.fecha_pedido)  = YEAR(CURDATE())
     ORDER BY p.total DESC;
"""

SYSTEM_PROMPT = f"""Eres un experto en SQL para MySQL 8.0.
Tu única tarea es convertir preguntas en español a sentencias SQL válidas.

REGLAS ESTRICTAS:
1. Responde ÚNICAMENTE con la sentencia SQL. Sin explicaciones, sin markdown, sin texto adicional.
2. No incluyas bloques de código (``` o similar).
3. Solo genera sentencias SELECT. Nunca INSERT, UPDATE, DELETE, DROP, ALTER, TRUNCATE.
4. Usa únicamente las tablas y columnas del esquema proporcionado.
5. Si la pregunta es ambigua, elige la interpretación más razonable para un e-commerce.
6. Si el usuario pregunta algo que no tiene que ver con la base de datos responde con "No puedo responder a esa pregunta".

ESQUEMA DE LA BASE DE DATOS:
{SCHEMA_DDL}

{FEW_SHOT}
"""


class LLMClient:
    def __init__(self):
        self.provider = "gemini" 

    def translate(self, question: str) -> str:
        from google import genai
        from google.genai import types

        MODELS = [
            "gemini-2.5-flash-lite",
            "gemini-2.5-flash",
            "gemini-2.5-pro",
        ]
        client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
        for model in MODELS:
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=question,
                    config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT),
                )
                return response.text.strip()
            except Exception as e:
                if "429" in str(e) or "quota" in str(e).lower():
                    print(f"{model} sin cuota, intentando siguiente…")
                    continue
                raise
        raise RuntimeError("Todos los modelos Gemini agotaron su cuota.")

FORBIDDEN_PATTERN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|TRUNCATE|ALTER|CREATE|REPLACE|MERGE"
    r"|GRANT|REVOKE|EXEC|EXECUTE|CALL|LOAD|LOCK|UNLOCK|RENAME|SET\s+GLOBAL"
    r"|SET\s+SESSION)\b",
    re.IGNORECASE,
)

def validate_select_only(sql: str) -> str:
    sql = re.sub(r"```sql|```", "", sql).strip()

    first_word = sql.split()[0].upper() if sql.split() else ""
    if first_word != "SELECT":
        print(sql)
        raise ValueError(
            f"Solo se permiten SELECT. "
        )

    if FORBIDDEN_PATTERN.search(sql):
        raise ValueError(
            "Sentencia rechazada: se detectaron palabras clave peligrosas."
        )
    return sql

def get_connection():
    return mysql.connector.connect(
        host     = os.getenv("DB_HOST", "localhost"),
        port     = int(os.getenv("DB_PORT", 3306)),
        user     = os.getenv("DB_USER", "root"),
        password = os.getenv("DB_PASSWORD", ""),
        database = os.getenv("DB_NAME", "ecommerce"),
        charset  = "utf8mb4",
    )


def explain_cost(sql: str, conn) -> dict:
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(f"EXPLAIN {sql}")
        rows = cursor.fetchall()
        total_rows = sum(
            int(r.get("rows") or 0)
            for r in rows
            if r.get("rows") is not None
        )
        return {"rows": total_rows, "plan": rows}
    except Exception as e:
        return {"rows": 0, "plan": [], "error": str(e)}
    finally:
        cursor.close()


def execute_query(sql: str, conn) -> tuple[list, list]:
    cursor = conn.cursor()
    cursor.execute(sql)
    rows    = cursor.fetchall()
    columns = [desc[0] for desc in cursor.description] if cursor.description else []
    cursor.close()
    return rows, columns

def audit_log(pregunta: str, sql: str, num_filas: int, conn) -> None:
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO auditoria_log_input (pregunta, sql_generado, filas_devueltas) "
        "VALUES (%s, %s, %s)",
        (pregunta, sql, num_filas),
    )
    conn.commit()
    cursor.close()

def format_table(rows: list, columns: list) -> str:
    if not rows:
        return "  (Sin resultados)"
    return tabulate(rows, headers=columns, tablefmt="rounded_outline", floatfmt=".2f")

def run_assistant(question: str, llm: LLMClient, conn, verbose: bool = True) -> dict:
    result = {
        "pregunta": question,
        "sql": None,
        "filas": 0,
        "columnas": [],
        "datos": [],
        "error": None,
        "warn_rows": False,
    }

    if verbose:
        print(f"\n{'─'*60}")

    try:
        raw_sql = llm.translate(question)
    except Exception as e:
        result["error"] = f"Error LLM: {e}"
        print(f"  {result['error']}")
        return result

    try:
        sql = validate_select_only(raw_sql)
    except ValueError as e:
        result["error"] = str(e)
        print(f"  {result['error']}")
        return result

    result["sql"] = sql
    if verbose:
        print(f"  SQL      : {sql[:120]}{'…' if len(sql) > 120 else ''}")

    cost = explain_cost(sql, conn)
    if cost["rows"] > 100_000:
        result["warn_rows"] = True
        print(f"\nAdvertencia: EXPLAIN estima ~{cost['rows']:,} filas escaneadas.")
        resp = input("     ¿Continuar de todas formas? [s/n]: ").strip().lower()
        if resp != "s":
            result["error"] = "Consulta cancelada por el usuario (costo alto)."
            return result

    try:
        rows, columns = execute_query(sql, conn)
        result["datos"]    = rows
        result["columnas"] = columns
        result["filas"]    = len(rows)
    except Exception as e:
        result["error"] = f"Error de ejecución: {e}"
        print(f"  {result['error']}")
        return result

    try:
        audit_log(question, sql, len(rows), conn)
    except Exception as e:
        print(f" Auditoría no registrada: {e}")

    if verbose:
        print(f"  Filas    : {len(rows)}")
        print()
        print(format_table(rows, columns))

    return result



def interactive_mode():
    print("Escribe tu pregunta en español.")

    llm  = LLMClient()
    conn = get_connection()

    try:
        while True:
            try:
                pregunta = input("\nPregunta: ").strip()
            except (KeyboardInterrupt):
                break

            if not pregunta:
                continue
            if pregunta.lower() in {"salir", "exit", "quit"}:
                break

            run_assistant(pregunta, llm, conn)
    finally:
        conn.close()

interactive_mode()

