# RCI PRO Web — prototipo 0.1.1

Aplicación pública de prueba para trasladar la memoria RCI de Excel a una plataforma web.

## Módulos incluidos

- Curvas densidad–área y geometría de área remota.
- Caudal y presión preliminar de rociadores.
- Montantes Clase I, II y III.
- Demanda combinada.
- Reserva de agua.
- Fuente por tanque o prueba de red pública.
- Evaluación preliminar de una bomba con puntos 0 %, 100 % y 150 %.
- Validación y descarga JSON/CSV.

## Ejecución local

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS/Linux
source .venv/bin/activate

pip install -r requirements.txt
streamlit run app.py
```

## Publicación en Streamlit Community Cloud

1. Cree una cuenta personal de GitHub.
2. Cree un repositorio, por ejemplo `rci-pro-web`.
3. Suba todos los archivos de esta carpeta.
4. Ingrese a Streamlit Community Cloud.
5. Conecte la cuenta de GitHub.
6. Seleccione el repositorio, la rama principal y `app.py`.
7. Defina un subdominio disponible y despliegue.

## Seguridad

No incluya contraseñas, tokens o datos privados en el repositorio. Este prototipo no necesita secretos.

## Advertencia técnica

Herramienta preliminar de apoyo. Debe validarse contra casos conocidos, listados de fabricante, ediciones contractuales y autoridad competente antes de uso profesional.

Autor del proyecto: Alex Garzon.
