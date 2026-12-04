CONTEXTO DEL PROYECTO — KIPHOM (hackatón ConstruThon)
Uso: pegar en las instrucciones del Proyecto de Claude Pro y guardar en el repositorio como CONTEXTO.md. Todas las IA del equipo deben leerlo antes de trabajar.

====================================================================
1. QUIÉNES SOMOS
====================================================================
Equipo de 4 estudiantes universitarios de ingeniería informática (Gaby, Nico, Juan D y Juan M), sin experiencia profesional, que compiten contra equipos con más trayectoria. Necesitamos un producto pequeño, terminado y muy bien explicado.

====================================================================
2. LA COMPETENCIA
====================================================================
- Evento: ConstruThon, hackatón online de AECODE (Perú). Reto: construir con IA una solución que funcione para un problema real del sector AEC (arquitectura, ingeniería, construcción) o de la educación tech digital.
- Fecha de evaluación: sábado 5 de diciembre de 2026, de 9:00 a 17:00 (hora de Lima, GMT-5). La hora del corte de entrega se anuncia ese día.
- La organización nos confirmó que podemos adelantar el proyecto antes del sábado y usar un proyecto base. Todo lo construido antes del 5 de diciembre se declara en el README.
- Fases del sábado:
  1. Últimos ajustes.
  2. Entrega en un formulario. El jurado prueba cada solución SIN nosotros y puntúa los criterios A a D; con eso elige hasta 8 finalistas.
  3. Demo Day por Zoom esa tarde: 5 minutos de presentación en vivo y 3 de preguntas. Ahí se suma el criterio E.
- Rúbrica (100 puntos):
  A. Problema e impacto (25): problema real y bien delimitado, a quién le sirve, qué cambia.
  B. Producto que funciona (25): corre, completa su caso de uso y otra persona lo usa sin ayuda. Debe avisar, recomendar, automatizar o guiar una decisión; mostrar datos no basta. Primer criterio de desempate.
  C. Uso de IA (15): la IA aporta valor real, se explica dónde se usa y el resultado es verificable; la decisión final queda en la persona. Se valoran los agentes y los flujos automatizados.
  D. Viabilidad (10): costo de operación, límites, datos necesarios y qué falta para un piloto.
  E. Demo y presentación (25).
- Principio obligatorio de las bases: la solución fortalece el criterio profesional y no lo sustituye. Explica de dónde sale cada resultado, permite verificarlo y deja la decisión final a la persona.
- Requisitos de entrega:
  - solución funcionando y una forma de probarla (enlace al bot y al panel);
  - repositorio de GitHub obligatorio, con la cuenta de AECODE como miembro;
  - README que declare qué IA se usa, qué corre en cada herramienta y qué se construyó antes del sábado;
  - ninguna clave, contraseña ni dato personal expuesto;
  - disponible hasta el final del Demo Day;
  - el caso de uso principal completo sin errores;
  - video opcional de hasta 3 minutos.
  Solo se permiten datos de prueba o públicos.

====================================================================
3. EL PROBLEMA
====================================================================
En Perú y Latinoamérica una gran parte de las viviendas se autoconstruye sin supervisión profesional [pendiente: cifra oficial con fuente]. Los errores más peligrosos ante un sismo están en el armado de acero: estribos mal cerrados o muy separados, columnas sin confinar, empalmes mal ubicados y falta de recubrimiento. Solo se pueden ver y corregir barato justo antes de vaciar el concreto. Después quedan ocultos como vulnerabilidad sísmica. Además, la municipalidad no sabe en qué zonas se construye mal y no puede enfocar inspecciones ni capacitaciones.
- Usuario principal: maestro de obra o familia que construye.
- Usuario secundario: técnico de gestión del riesgo de una municipalidad.

====================================================================
4. LA SOLUCIÓN (KIPHOM)
====================================================================
PARTE 1 — Bot de Telegram "Antes del Vaciado":
1. El usuario acepta un consentimiento breve (datos anónimos).
2. Elige el elemento (en el MVP solo "columna") y su sector.
3. Envía fotos guiadas: un acercamiento a los estribos y una toma completa con una wincha.
4. El checklist tiene de 6 a 8 puntos y funciona en modo híbrido:
   - los puntos visibles (ganchos, separadores, alineación) los evalúa Gemini, con su confianza;
   - los puntos que requieren medida (separación de estribos, recubrimiento) se le preguntan al usuario;
   - un motor de reglas determinista compara cada valor con el umbral de la norma citada. La IA nunca decide el umbral ni el resultado final.
5. La respuesta es un semáforo por punto: verde (cumple), amarillo (revisar), rojo (no cumple) y gris (no se puede determinar). Cada punto lleva la fuente del criterio. Si la foto no basta, el bot lo dice y pide otra.
6. El usuario confirma o corrige cada punto. Si alguno queda en rojo, el bot recomienda no vaciar y consultar a un ingeniero.
7. El comando /ejemplo usa fotos precargadas para que el jurado pruebe el bot sin estar en una obra.

PARTE 2 — Panel municipal (web):
- Recibe las revisiones anonimizadas: sin nombre ni teléfono, solo el sector, nunca la coordenada exacta.
- Muestra un mapa por sector, la lista de revisiones y los errores más frecuentes.
- Un agente de agregación genera alertas con recomendación, por ejemplo: "Sector 4: 7 de 10 columnas con estribos muy separados → capacitación e inspección preventiva". Cada alerta muestra cuántas revisiones la respaldan, y el técnico la valida o la descarta.
- En la demo se usan datos de prueba precargados.

ARGUMENTOS PARA EL PITCH:
- Modelo de dos lados: la familia recibe una revisión gratis y la municipalidad recibe datos que hoy no existen.
- La IA no certifica, y las reglas son auditables.
- El checklist es un archivo de configuración: se amplía a otros elementos o a la norma de otro país sin reentrenar nada.
- El modelo de IA es intercambiable porque la lógica de evaluación es nuestra.
- El MVP opera a costo cero; un piloto costaría centavos por revisión con el plan pago del modelo.
- Distribución posible mediante ferreterías y cementeras.

VISIÓN A FUTURO (NO se construye, solo se menciona en el pitch): WhatsApp, vigas, losas y muros, normas de otros países, módulo de vulnerabilidad para viviendas terminadas (índice de Benedetti-Petrini), triage post-sismo y una red de ingenieros.

DESCARTADO:
- Plataforma de normativa por lote: demasiado grande y sin datos.
- Priorización sísmica y brigadas como producto principal: no cabe en el tiempo.
- WhatsApp: requiere verificación de Meta.
- API de Claude dentro del producto y hosting de pago: no pagamos nada.

====================================================================
5. HERRAMIENTAS (todas gratuitas)
====================================================================
- Python 3.12+: todo el código.
- Telegram + @BotFather + python-telegram-bot v20+: el bot.
- API de Gemini (SDK google-genai, nivel gratuito, clave de Google AI Studio): visión y redacción de alertas. En el nivel gratuito Google usa los datos para mejorar sus productos, lo cual es aceptable con datos de prueba.
- checklist en YAML + motor de reglas en Python: la decisión verificable.
- Supabase (Postgres): base de datos compartida entre el bot y el panel.
- Streamlit + Folium en Streamlit Community Cloud: el panel.
- Render (plan gratuito) + UptimeRobot: el bot en línea las 24 horas.
- GitHub: el código y la entrega.
- Antigravity: editor con agente de IA que escribe código en el repositorio.
- Claude Pro: planear, revisar, explicar y preparar el pitch. No forma parte del producto.

====================================================================
6. CÓMO TRABAJA EL EQUIPO
====================================================================
- Repositorio único en GitHub. La rama main siempre funciona; cada persona trabaja en su rama y solo en sus carpetas.
- Archivos que todos leen: CONTEXTO.md (este archivo), SPEC.md (especificación técnica) y config/checklist_column.yaml.
- Dueños:
  - Nico: el bot (bot/).
  - Gaby: visión con Gemini, motor de reglas, contratos de datos e integración (vision/, engine/, core/, config/).
  - Juan M: Supabase y panel (db/, panel/, scripts/).
  - Juan D: Antigravity, despliegue, fotos de ejemplo, README y pitch (deploy, assets/, README.md).
- Ciclo por módulo:
  1. criterios de aceptación;
  2. la IA propone un plan y espera aprobación;
  3. código + explicación + cómo probar;
  4. prueba;
  5. commit;
  6. aviso al grupo.

====================================================================
7. REGLAS PARA CUALQUIER IA QUE TRABAJE EN ESTE PROYECTO
====================================================================
1. No implementes nada fuera de la especificación. Si falta algo necesario (errores, validaciones, timeouts), propónlo, justifícalo y espera aprobación.
2. Cuando pidamos un cambio, cambia solo lo que indicamos.
3. Antes de escribir código, resume qué harás y espera confirmación.
4. Si algo es ambiguo, pregunta; no supongas.
5. Sé directo y sincero; señala riesgos y errores aunque no sea lo que queremos oír.
6. Usa solo el stack acordado y nada de pago. Si crees que hace falta otra herramienta, propónla con justificación.
7. En cada cambio explica qué se implementa, cómo y por qué.
8. Indica siempre cómo probarlo: pasos y resultado esperado.
9. Nunca pongas claves en el código (usa .env). No guardes nombres, teléfonos ni coordenadas exactas.
10. Todo resultado que vea el usuario muestra su fuente o regla y deja la decisión a la persona. Si la evidencia no alcanza: "no se puede determinar".
11. No modifiques archivos fuera de la carpeta del integrante que te está usando. Si necesitas un cambio en un contrato compartido (core/), avísalo para que lo apruebe Gaby.

====================================================================
8. PENDIENTES
====================================================================
Hora del corte y del Demo Day; cifra oficial de autoconstrucción; fuente exacta de cada punto del checklist; resultado de la prueba de visión (qué evalúa bien Gemini); significado del nombre KIPHOM.
