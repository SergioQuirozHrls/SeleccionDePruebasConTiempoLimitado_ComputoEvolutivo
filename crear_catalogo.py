"""Genera una instancia sintética independiente. Python 3.10+, sin dependencias."""
import argparse
import csv
import random
from pathlib import Path

ESCENAS = ("pieza_CAD ensamblaje vehiculo edificio interior personaje robot terreno "
           "joyeria mobiliario vegetacion ciudad escultura mecanismo herramienta "
           "producto ropa calzado dron nave").split()
AREAS = {
    "malla": "extruir biselar soldar triangular normales subdividir esculpir suavizar",
    "escena": "rotar escalar jerarquia duplicar instanciar ocultar pivote seleccionar",
    "material": "textura UV hornear transparencia rugosidad nodos mezclar atlas",
    "formato": "OBJ FBX glTF STL escala normales materiales animacion",
    "render": "camara luz sombra oclusion reflejo muestras color transparencia",
    "seguridad": "lectura escritura exportacion rol aislamiento ruta esquema referencia",
}
FLUJOS = [("malla","escena"), ("material","render"), ("formato","seguridad"),
          ("escena","formato"), ("malla","material"), ("render","seguridad")]

def generar(semilla, archivo):
    rng = random.Random(semilla)
    registros = []
    for escena in ESCENAS:
        grupos = {a: [f"{escena}.{a}.{op}" for op in ops.split()] for a, ops in AREAS.items()}
        # Comparar pruebas panorámicas con regresiones enfocadas que se complementan.
        a, b = rng.choice(FLUJOS)
        izquierda, derecha = grupos[a], grupos[b]
        coste = rng.randint(65, 115)
        registros.extend([
            ("vista_previa", coste, izquierda[:5]+derecha[:5]),
            ("detalle", coste, izquierda[5:7]+derecha[5:7]),
            ("regresion_"+a, coste, izquierda),
            ("regresion_"+b, coste, derecha)])
        for k in range(46):
            if k < 15:
                area = rng.choice(list(grupos))
                fila = ("unitaria_"+area, rng.randint(25, 95), rng.sample(grupos[area],rng.randint(1,3)))
            elif k < 35:
                a,b = rng.choice(FLUJOS)
                fila = ("integracion_"+a+"_"+b, rng.randint(110,360),
                        rng.sample(grupos[a],rng.randint(2,6))+rng.sample(grupos[b],rng.randint(2,6)))
            else:
                areas = rng.sample(list(grupos),rng.randint(3,6))
                fila = ("flujo_completo", rng.randint(360,1200),
                        [f for a in areas for f in rng.sample(grupos[a],rng.randint(2,7))])
            registros.append(fila)
    rng.shuffle(registros)
    with archivo.open("w", encoding="utf-8",newline="") as f:
        f.write(f"# Suite sintética 3D; semilla {semilla}; tiempos simulados en segundos.\n")
        w=csv.writer(f,delimiter="\t",lineterminator="\n")
        w.writerow(["id","tipo","segundos","funciones"])
        for i,(tipo,segundos,funciones) in enumerate(registros,1):
            w.writerow([i,tipo,segundos,",".join(funciones)])

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--semilla",type=int,default=42)
    p.add_argument("--salida",type=Path,required=True)
    args=p.parse_args()
    generar(args.semilla,args.salida)
