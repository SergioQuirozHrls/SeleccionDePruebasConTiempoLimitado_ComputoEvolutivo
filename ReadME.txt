Selección de pruebas 3D — estudio sintético, Python 3.10+
Extraer el ZIP completo y abrir PowerShell en la carpeta extraída.

Decisión de un pull request (una corrida, límite de búsqueda por método ~1 s):
py simulacion_3d_v3.py --evento pr

Experimento de 100 semillas sobre el MISMO catálogo fijo:
py simulacion_3d_v3.py --evento pr --corridas 100 --semilla 10000 --salida resultados_pr.json

Exportación directa a CSV por evento (ej. 100 corridas con semilla base 10000):
python simulacion_3d_v3.py --evento pr --corridas 100 --semilla 10000 --csv resultados_pr_100.csv
python simulacion_3d_v3.py --evento merge --corridas 100 --semilla 10000 --csv resultados_merge_100.csv
python simulacion_3d_v3.py --evento deploy --corridas 100 --semilla 10000 --csv resultados_deploy_100.csv

Para merge o deploy usar --evento merge o --evento deploy. El límite es aproximado:
el programa comprueba el reloj entre operaciones y puede terminar la última operación
después del límite. El genético para antes tras 240 intentos consecutivos sin mejorar
la mejor pareja (cobertura, menor duración). El algoritmo usa la biblioteca estándar.

La suite v3 contiene 20 escenas con aspectos de malla, escena, materiales, formatos,
render y seguridad. Los tiempos son simulados para un ejecutor secuencial; no son
mediciones de una aplicación comercial. El presupuesto es el 1%, 3% o 5% del
tiempo acumulado. Las 100 corridas miden variabilidad experimental: en CI se toma
una sola decisión. El tiempo de búsqueda se añade a la ejecución de la suite.

Generador opcional (el comparador siempre lee el TXT):
py crear_catalogo.py --semilla 73 --salida control73.txt
py simulacion_3d_v3.py --datos control73.txt --evento pr --corridas 10

Se diseñaron pruebas panorámicas y especializadas con solapamiento deliberado;
se usó el catálogo de semilla 42 durante el desarrollo. Repetir en catálogos
independientes antes de generalizar. Para el control original, copiar pruebas_3d.txt
al directorio y usar --datos pruebas_3d.txt.

Greedy usa ganancia marginal por segundo, mejor prueba individual e intercambio
1 a 1. El genético híbrido paga la construcción de esta semilla dentro de su tiempo.
Usa torneo de hasta 3, hasta 24 individuos distintos, dos élites y cruce por bloque.
Su mutación reconstruye alternativas en hasta dos bloques, con pruebas individuales,
pares y una muestra de triples. Aprovecha componentes independientes de cobertura;
para un catálogo conectado trabaja con bloques aleatorios y evalúa los solapamientos.
La mejora corresponde al método híbrido completo; no se ha aislado el aporte del cruce.

El CSV incluye el ID de cada prueba elegida para auditar la cobertura y la suma
de duraciones. Los segundos de búsqueda se midieron en la máquina de desarrollo;
pueden variar en Windows. Las semillas se mantienen fijas, pero un límite de reloj
puede cambiar el último candidato que se evalúa. Comparar las dos versiones del
algoritmo sobre el mismo catálogo: cambiar los datos y el método simultáneamente
no permite atribuir toda la diferencia a uno solo.
