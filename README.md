# Setuponks

Software de ingenieria de pista en tiempo real para **iRacing**. Se conecta a la sesion activa del simulador para leer el vehiculo, el circuito y las condiciones reales de pista (temperatura de asfalto, lluvia, viento y altitud) y calcular ajustes de setup orientados a dos filosofias: **Setup Seguro** o **Setup Esports**.

## Descarga e instalacion

En la seccion **Releases** de este repositorio estan disponibles los ejecutables para Windows (no requieren tener instalado Python ni Node.js):

- `Setuponks-Instalador-v1.3.0.exe`: instalador clásico con aceptación de términos/copyright y acceso directo en el escritorio.
- `Setuponks-Portable-v1.3.0.exe`: version portable sin instalacion.

Nota para el modo flotante sobre iRacing: en `Options -> Graphics` dentro de iRacing, desmarca `Fullscreen` y `Border` (modo ventana sin bordes). Con `Alt + Tab` o la tecla `F8` se alterna entre la ventana completa y la vista compacta sobre el juego.

## Funciones principales

- **Lectura automatica via iRacing SDK**: detecta carro, pista, clima en tiempo real y lee el garaje activo (`CarSetup`) tanto en espanol como en ingles, y en unidades metricas (`kPa`, `L`, `mm`) o imperiales (`psi`, `gal`, `in`).
- **Dos modos de configuracion (Seguro vs Esports)**:
  - **Seguro**: prioriza estabilidad en frenada, traccion trasera y margen de combustible.
  - **Esports**: configuracion agresiva con mayor *rake*, menor carga de aleron y TC, diferencial mas libre, freno atrasado para *trail-braking* y combustible ajustado al peso minimo.
- **Sincronizacion con carpeta My Setups**: copia e importa archivos `.sto` directamente en `Documents\iRacing\setups\<carro>\!_Setuponks` y permite guardar el setup actual del juego en un clic.
- **Lectura de archivos de telemetria (`.ibt`)**: analiza vueltas grabadas con `Alt + L` para detectar bloqueos de freno sin ABS, neumaticos frios o sobrecalentados, roce con el suelo y consumo real por vuelta.

## Desarrollo desde codigo fuente

Si cuentas con Python 3.11+ y Node.js 20+:

- Ejecuta `iniciar-setuponks.bat` para levantar el entorno local.
- Ejecuta `publicar-release.bat` para compilar nuevos ejecutables en `frontend\release\`.
