# 🏎️ Setuponks — Ingeniero de Pista Inteligente para iRacing

**Setuponks** es un ingeniero de pista en tiempo real para **iRacing**. En lugar de copiar archivos `.sto` estáticos hechos por otros pilotos a 22 °C, **se conecta en vivo a tu sesión de iRacing** para detectar **qué carro vas a manejar, en qué circuito estás y las condiciones exactas de la pista** (temperatura de asfalto, lluvia *Tempest*, viento y altitud) para ajustar el carro a **tu comodidad al volante**.

---

## 🚀 Descarga rápida para jugar (Sin instalar Python ni Node.js)

1. Ve a la sección **[Releases](../../releases)** (a la derecha de esta página en GitHub).
2. Descarga cualquiera de las dos opciones:
   - **`Setuponks-Instalador-v1.0.0.exe`** *(Recomendado)*: instala en un clic, crea acceso directo en el Escritorio y abre al instante.
   - **`Setuponks-Portable-v1.0.0.exe`**: ejecutable portable que puedes abrir directamente sin instalar.
3. Abre **Setuponks** antes o durante tu sesión de **iRacing**.

> **Nota de Windows SmartScreen:** Como es un ejecutable nuevo sin firma comercial de Microsoft, si Windows muestra *"Windows protegió su PC"*, haz clic en **"Más información"** → **"Ejecutar de todas formas"**.

> **requisito visual para el Overlay dentro de iRacing:** En `Options -> Graphics` dentro de iRacing, usa el modo **Ventana sin bordes (Borderless Windowed)** (*Fullscreen* desmarcado y *Border* desmarcado). Así Windows permite que el HUD `Always-on-Top` flote encima del garaje del juego.

---

## ✨ Qué hace Setuponks

- **Detección 100% Automática vía iRacing SDK**: lee en tiempo real Carro, Circuito, Temperatura del Asfalto (`TrackTemp`), Aire, Viento, Humedad, Lluvia (`TrackWetness` 0–6) y si la serie es **Open** o **Fixed Setup**.
- **Checklist del Garaje en Vivo**: compara lo que tienes puesto en el garaje (`CarSetup` YAML) contra el valor recomendado y **marca cada ajuste en verde (`✓`) automáticamente** apenas pulsas *Apply* en iRacing.
- **Perfil de Comodidad del Piloto**: elige si prefieres un chasis **Seguro y Estable**, **Balanceado** o **Ágil / Rotación**, suavidad en pianos, confianza en frenada y duración de carrera (con **calculadora automática de combustible**).
- **Traductor de Sensaciones (*"¿Qué sientes en pista?"*)**: marca síntomas reales (*"No entra a la curva"*, *"Se va la cola frenando"*, *"Patina al acelerar"*, *"Rebota en pianos"*) y obtén los clics exactos para ese carro.
- **Cambio Inteligente `Alt + Tab` ↔ `Always-on-Top`**:
  - En tu escritorio o al hacer **`Alt + Tab`**, ves el **Dashboard Completo**.
  - Al volver a entrar a **iRacing**, la ventana se convierte sola en un **Overlay compacto `Always-on-Top`** a un lado del garaje.
  - También puedes alternar manualmente en cualquier momento pulsando **`F8`**, o abrir `http://127.0.0.1:8765` en un segundo monitor o tablet.

---

## 🛠️ Ejecución desde código fuente (Desarrolladores)

Si clonaste el repositorio con Git y tienes **Python 3.11+** y **Node.js 20+**:

- Haz doble clic en **`iniciar-setuponks.bat`** (la primera vez creará automáticamente el entorno `.venv`, instalará dependencias y compilará la interfaz).
- Para generar nuevos instaladores `.exe` para Releases, ejecuta **`publicar-release.bat`**.
