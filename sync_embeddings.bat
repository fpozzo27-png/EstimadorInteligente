@echo off
echo Iniciando sincronización automática de Embeddings...
cd "C:\Users\Usuario\Desktop\Mr Estimator"

:: Ejecutar el script de Python
python scripts\seed_embeddings.py

echo.
echo Sincronización finalizada.
:: Descomenta la siguiente línea si quieres que la ventana negra se quede abierta para ver el resultado
:: pause
