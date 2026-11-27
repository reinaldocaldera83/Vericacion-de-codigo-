
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = "0.0.0.0"
PORT = int(os.environ.get("PORT", 8000))
CLAVE_SECRETA = os.environ.get("CLAVE_SECRETA", secrets.token_hex(32)).encode("utf-8")
TIEMPO_EXPIRACION = 120
URL_DESTINO = "https://www.atom.bio/umbv_atmeb"
RUTA_LOGO = "/home/estudiante/Descarga/logo.jpg"

firmas_usadas = {}
lock_estado = threading.Lock()


def limpiar_firmas_expiradas():
    ahora = int(time.time())
    for f in [k for k, exp in firmas_usadas.items() if exp < ahora]:
        del firmas_usadas[f]


def firmar_reto(respuesta: str, pos_x: int, marca_tiempo: int) -> str:
    mensaje = f"{respuesta}:{pos_x}:{marca_tiempo}".encode("utf-8")
    return hmac.new(CLAVE_SECRETA, mensaje, hashlib.sha256).hexdigest()


def crear_reto() -> dict:
    op = secrets.choice(["suma", "resta", "multiplicacion"])
    if op == "suma":
        n1, n2 = secrets.randbelow(15) + 1, secrets.randbelow(15) + 1
        resp, preg = str(n1 + n2), f"¿Cuánto es {n1} + {n2}?"
    elif op == "resta":
        n1 = secrets.randbelow(15) + 5
        n2 = secrets.randbelow(n1) + 1
        resp, preg = str(n1 - n2), f"¿Cuánto es {n1} - {n2}?"
    else:
        n1, n2 = secrets.randbelow(9) + 1, secrets.randbelow(9) + 1
        resp, preg = str(n1 * n2), f"¿Cuánto es {n1} × {n2}?"

    # Posición objetivo del rompecabezas (entre 80px y 260px)
    pos_x = secrets.randbelow(181) + 80
    pos_y = secrets.randbelow(61) + 20
    ts = int(time.time())

    with lock_estado:
        limpiar_firmas_expiradas()

    return {
        "pregunta": preg,
        "pos_x": pos_x,
        "pos_y": pos_y,
        "marca_tiempo": ts,
        "firma": firmar_reto(resp, pos_x, ts),
    }


HTML_PAGINA = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Verificación humana - ATMEB</title>
  <style>
    body {
      font-family: Arial, sans-serif; min-height: 100vh; margin: 0; padding: 20px 16px;
      box-sizing: border-box; display: flex; align-items: center; justify-content: center;
      background-color: #1e293b;
      background-image: linear-gradient(rgba(15, 23, 42, 0.72), rgba(15, 23, 42, 0.72)), url('/logo.jpg');
      background-size: cover; background-position: center; background-attachment: fixed;
    }
    body.sin-fondo { background-image: none; background-color: #f3f4f6; }
    .tarjeta {
      width: 100%; max-width: 390px; background: rgba(255, 255, 255, 0.97);
      padding: 24px 20px; border-radius: 12px; box-shadow: 0 8px 24px rgba(0, 0, 0, 0.28);
    }
    .cabecera-img { text-align: center; margin-bottom: 10px; }
    .cabecera-img img { width: 76px; height: 76px; border-radius: 50%; object-fit: cover; border: 2px solid #1e3a8a; }
    h2 { text-align: center; margin: 0 0 4px 0; color: #1e3a8a; font-size: 20px; }
    .subtitulo { text-align: center; font-size: 12px; color: #4b5563; margin-bottom: 16px; }
    .campo { margin-bottom: 12px; }
    label { display: block; font-weight: bold; margin-bottom: 4px; font-size: 13px; color: #111827; }
    input[type="text"], input[type="number"] {
      width: 100%; padding: 9px; box-sizing: border-box; border: 1px solid #d1d5db; border-radius: 6px; font-size: 14px;
    }
    /* Estilos del Rompecabezas */
    .caja-puzzle { margin-bottom: 14px; user-select: none; }
    .tablero-puzzle {
      position: relative; width: 320px; height: 130px; margin: 0 auto;
      border-radius: 8px; overflow: hidden; border: 2px solid #cbd5e1;
      background-color: #1e3a8a;
      background-image: linear-gradient(135deg, #1e3a8a 0%, #2563eb 100%);
    }
    .tablero-puzzle img.fondo-p {
      width: 320px; height: 130px; object-fit: cover; display: block;
    }
    .hueco-puzzle {
      position: absolute; width: 44px; height: 44px;
      background: rgba(0, 0, 0, 0.65); border: 2px dashed #facc15;
      border-radius: 6px; box-sizing: border-box;
    }
    .pieza-puzzle {
      position: absolute; width: 44px; height: 44px; left: 10px;
      border: 2px solid #ffffff; border-radius: 6px; box-sizing: border-box;
      box-shadow: 0 0 10px rgba(0,0,0,0.6);
      background-color: #3b82f6;
      background-size: 320px 130px;
    }
    .barra-deslizador {
      width: 320px; margin: 8px auto 0 auto;
    }
    .barra-deslizador input[type="range"] {
      width: 100%; cursor: pointer; accent-color: #1e40af;
    }
    button {
      width: 100%; padding: 11px; cursor: pointer; background-color: #1e40af;
      color: #fff; border: none; border-radius: 6px; font-size: 15px; font-weight: bold;
    }
    button:hover { background-color: #1e3a8a; }
    .trampa { position: absolute; left: -9999px; }
    #resultado { margin-top: 10px; font-weight: bold; text-align: center; font-size: 14px; }
    .caja-qr { margin-top: 14px; padding-top: 12px; border-top: 1px dashed #d1d5db; text-align: center; }
    .caja-qr p { font-size: 12px; color: #4b5563; margin: 0 0 6px 0; }
    .caja-qr img { width: 120px; height: 120px; border: 1px solid #e5e7eb; border-radius: 6px; padding: 4px; background: #fff; }
    .fila-enlace { display: flex; gap: 6px; margin-top: 6px; }
    .fila-enlace input { font-size: 11px; padding: 6px; background: #f9fafb; color: #374151; }
    .btn-mini { width: auto; padding: 6px 10px; font-size: 11px; background-color: #059669; }
    .opciones-fondo { display: flex; gap: 6px; margin-top: 10px; padding-top: 10px; border-top: 1px solid #e5e7eb; }
    .btn-fondo { background-color: #475569; font-size: 11px; padding: 7px; }
  </style>
</head>
<body>
  <div class="tarjeta">
    <div class="cabecera-img"><img src="/logo.jpg" alt="Escudo ATMEB" onerror="this.style.display='none'"></div>
    <h2>Verificación humana</h2>
    <p class="subtitulo">Academia Técnica Militar del Ejército Bolivariano</p>
    <form id="form-verificacion">
      <div class="campo">
        <label for="usuario">Nombre o correo</label>
        <input type="text" id="usuario" name="usuario" placeholder="Ej. Juan Pérez" required>
      </div>
      <div class="trampa" aria-hidden="true">
        <label for="web_extra">Sitio web</label>
        <input type="text" id="web_extra" name="web_extra" tabindex="-1" autocomplete="off">
      </div>
      <div class="campo">
        <label id="etiqueta-reto" for="respuesta">Cargando reto...</label>
        <input type="number" id="respuesta" name="respuesta" placeholder="Escribe el resultado" required>
      </div>
      <div class="caja-puzzle">
        <label>Rompecabezas: desliza la pieza hasta el cuadro amarillo</label>
        <div class="tablero-puzzle" id="tablero">
          <img class="fondo-p" src="/logo.jpg" alt="" onerror="this.style.display='none'">
          <div class="hueco-puzzle" id="hueco"></div>
          <div class="pieza-puzzle" id="pieza"></div>
        </div>
        <div class="barra-deslizador">
          <input type="range" id="slider-puzzle" min="10" max="266" value="10">
        </div>
      </div>
      <button type="submit">Verificar y continuar</button>
    </form>
    <p id="resultado"></p>
    <div class="caja-qr">
      <p><strong>Acceso rápido móvil (QR y enlace)</strong></p>
      <img id="img-qr" alt="Código QR" />
      <div class="fila-enlace"><input type="text" id="url-directa" readonly /><button type="button" class="btn-mini" id="btn-copiar">Copiar</button></div>
    </div>
    <div class="opciones-fondo">
      <button type="button" class="btn-fondo" id="btn-alternar-fondo">Quitar / Poner fondo</button>
      <button type="button" class="btn-fondo" id="btn-cambiar-img">Elegir otro fondo</button>
      <input type="file" id="input-fondo" accept="image/*" style="display:none;">
    </div>
  </div>
EOF
cat << 'EOF' >> /home/estudiante/Documentos/wep_puzzle.py
  <script>
    let retoActual = null;
    const slider = document.getElementById("slider-puzzle");
    const pieza = document.getElementById("pieza");
    const hueco = document.getElementById("hueco");

    slider.addEventListener("input", () => {
      pieza.style.left = slider.value + "px";
    });

    function inicializarQR() {
      const urlActual = window.location.href;
      document.getElementById("url-directa").value = urlActual;
      document.getElementById("img-qr").src = "https://qrserver.com" + encodeURIComponent(urlActual);
    }

    document.getElementById("btn-copiar").addEventListener("click", () => {
      const campo = document.getElementById("url-directa");
      campo.select();
      navigator.clipboard.writeText(campo.value);
      const btn = document.getElementById("btn-copiar");
      btn.textContent = "¡Copiado!";
      setTimeout(() => { btn.textContent = "Copiar"; }, 1500);
    });

    document.getElementById("btn-alternar-fondo").addEventListener("click", () => { document.body.classList.toggle("sin-fondo"); });
    document.getElementById("btn-cambiar-img").addEventListener("click", () => { document.getElementById("input-fondo").click(); });
    document.getElementById("input-fondo").addEventListener("change", (e) => {
      const archivo = e.target.files;
      if (!archivo) return;
      const lector = new FileReader();
      lector.onload = (ev) => {
        document.body.classList.remove("sin-fondo");
        document.body.style.backgroundImage = `linear-gradient(rgba(15, 23, 42, 0.72), rgba(15, 23, 42, 0.72)), url('${ev.target.result}')`;
      };
      lector.readAsDataURL(archivo);
    });

    async function cargarReto() {
      const resp = await fetch("/api/reto");
      retoActual = await resp.json();
      document.getElementById("etiqueta-reto").textContent = retoActual.pregunta;
      document.getElementById("respuesta").value = "";

      // Posicionar hueco y pieza del rompecabezas
      hueco.style.left = retoActual.pos_x + "px";
      hueco.style.top = retoActual.pos_y + "px";
      pieza.style.top = retoActual.pos_y + "px";
      pieza.style.left = "10px";
      pieza.style.backgroundImage = "url('/logo.jpg')";
      pieza.style.backgroundPosition = `-${retoActual.pos_x}px -${retoActual.pos_y}px`;
      slider.value = 10;
    }

    document.getElementById("form-verificacion").addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!retoActual) return;
      const payload = {
        usuario: document.getElementById("usuario").value.trim(),
        web_extra: document.getElementById("web_extra").value,
        respuesta: document.getElementById("respuesta").value.trim(),
        puzzle_x: parseInt(slider.value, 10),
        marca_tiempo: retoActual.marca_tiempo,
        firma: retoActual.firma
      };
      const resp = await fetch("/api/verificar", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      const data = await resp.json();
      const salida = document.getElementById("resultado");
      salida.textContent = data.mensaje;
      salida.style.color = data.ok ? "green" : "crimson";
      if (data.ok && data.url) {
        setTimeout(() => { window.location.href = data.url; }, 1000);
      } else {
        cargarReto();
      }
    });

    inicializarQR();
    cargarReto();
  </script>
</body>
</html>
"""


class ServidorReutilizable(ThreadingHTTPServer):
    allow_reuse_address = True


class ManejadorVerificacion(BaseHTTPRequestHandler):
    def _enviar_json(self, estado: int, contenido: dict):
        cuerpo = json.dumps(contenido).encode("utf-8")
        self.send_response(estado)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def _enviar_html(self, html: str):
        cuerpo = html.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def _enviar_logo(self):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        rutas = [RUTA_LOGO, "/home/estudiante/Descargas/logo.jpg", "/home/estudiante/Descarga/logo.png", "/home/estudiante/Descargas/logo.png", os.path.join(base_dir, "logo.jpg"), os.path.join(base_dir, "logo.png")]
        for ruta in rutas:
            if os.path.isfile(ruta):
                with open(ruta, "rb") as f:
                    datos = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "image/png" if ruta.lower().endswith(".png") else "image/jpeg")
                self.send_header("Content-Length", str(len(datos)))
                self.end_headers()
                self.wfile.write(datos)
                return
        self.send_error(404, "Logo no encontrado")

    def do_GET(self):
        if self.path == "/":
            self._enviar_html(HTML_PAGINA)
        elif self.path == "/api/reto":
            self._enviar_json(200, crear_reto())
        elif self.path == "/logo.jpg":
            self._enviar_logo()
        else:
            self._enviar_json(404, {"ok": False, "mensaje": "Ruta no encontrada"})

    def do_POST(self):
        if self.path != "/api/verificar":
            self._enviar_json(404, {"ok": False, "mensaje": "Ruta no encontrada"})
            return
        try:
            longitud = int(self.headers.get("Content-Length", 0))
            if longitud <= 0 or longitud > 10240:
                self._enviar_json(400, {"ok": False, "mensaje": "Tamaño inválido"})
                return
            datos = json.loads(self.rfile.read(longitud))
        except (ValueError, json.JSONDecodeError):
            self._enviar_json(400, {"ok": False, "mensaje": "JSON inválido"})
            return

        if not isinstance(datos, dict) or datos.get("web_extra"):
            self._enviar_json(400, {"ok": False, "mensaje": "Petición rechazada."})
            return

        ahora = int(time.time())
        try:
            marca_tiempo = int(datos.get("marca_tiempo", 0))
            puzzle_x = int(datos.get("puzzle_x", 0))
        except (ValueError, TypeError):
            self._enviar_json(400, {"ok": False, "mensaje": "Datos inválidos."})
            return

        if ahora - marca_tiempo > TIEMPO_EXPIRACION or marca_tiempo > ahora + 5:
            self._enviar_json(400, {"ok": False, "mensaje": "El reto ha expirado. Intenta de nuevo."})
            return

        respuesta = str(datos.get("respuesta", "")).strip()
        firma_recibida = str(datos.get("firma", ""))

        with lock_estado:
            limpiar_firmas_expiradas()
            if not firma_recibida or firma_recibida in firmas_usadas:
                self._enviar_json(400, {"ok": False, "mensaje": "Reto inválido o ya utilizado."})
                return

            # Tolerancia de +-6 píxeles para encajar la pieza del rompecabezas
            valido = False
            for tolerancia in range(-6, 7):
                if hmac.compare_digest(firma_recibida, firmar_reto(respuesta, puzzle_x + tolerancia, marca_tiempo)):
                    valido = True
                    break

            if not valido:
                self._enviar_json(400, {"ok": False, "mensaje": "Respuesta o rompecabezas incorrecto. Intenta de nuevo."})
                return

            firmas_usadas[firma_recibida] = marca_tiempo + TIEMPO_EXPIRACION

        usuario = str(datos.get("usuario", "Usuario")).strip() or "Usuario"
        self._enviar_json(200, {"ok": True, "mensaje": f"¡Verificación exitosa, {usuario}! Redirigiendo...", "url": URL_DESTINO})


if __name__ == "__main__":
    servidor = ServidorReutilizable((HOST, PORT), ManejadorVerificacion)
    print(f"Servidor activo en http://127.0.0.1:{PORT}")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido.")
        servidor.server_close()
