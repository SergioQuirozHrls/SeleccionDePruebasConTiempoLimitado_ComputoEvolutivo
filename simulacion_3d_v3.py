"""Python 3.10+. Ejemplo: python simulacion_3d_v3.py --evento merge --corridas 3"""
from pathlib import Path
import csv
import argparse
import json
import random
import statistics
from dataclasses import dataclass
from time import perf_counter

EVENTOS = {"pr": 1, "merge": 3, "deploy": 5}


@dataclass(frozen=True)
class Prueba:
    tipo: str
    segundos: int
    funciones: int  # Máscara de bits: un bit por función o control.


def leer_catalogo(ruta):
    pruebas, ids, funciones = [], [], {}
    vistos = set()
    with ruta.open(encoding="utf-8-sig", newline="") as archivo:
        filas = csv.DictReader((linea for linea in archivo if linea.strip() and not linea.startswith("#")), delimiter="\t")
        if filas.fieldnames != ["id", "tipo", "segundos", "funciones"]:
            raise ValueError("Se esperaba el encabezado id, tipo, segundos, funciones separado por tabuladores.")
        for fila in filas:
            if None in fila or None in fila.values():
                raise ValueError(f"Registro incompleto o con columnas extra: {fila}")
            identificador = int(fila["id"])
            duracion = int(fila["segundos"])
            nombres = [f.strip() for f in fila["funciones"].split(",")]
            if identificador in vistos or duracion <= 0 or not all(nombres) or not fila["tipo"].strip():
                raise ValueError(f"Datos inválidos en la prueba {identificador}")
            vistos.add(identificador)
            mascara = 0
            for nombre in nombres:
                indice = funciones.setdefault(nombre, len(funciones))
                mascara |= 1 << indice
            pruebas.append(Prueba(fila["tipo"], duracion, mascara))
            ids.append(identificador)
    if len(pruebas) < 2:
        raise ValueError("El catálogo debe tener al menos dos pruebas.")
    return pruebas, ids, list(funciones)


def indices(bits):
    while bits:
        bit = bits & -bits
        yield bit.bit_length() - 1
        bits ^= bit


def evaluar(x, pruebas):
    union = tiempo = 0
    for i in indices(x):
        union |= pruebas[i].funciones
        tiempo += pruebas[i].segundos
    return union.bit_count(), -tiempo  # max() desempata por menor duración.


def sin_cada(ids, pruebas):
    """Cobertura de las demás pruebas cuando se retira cada prueba seleccionada."""
    prefijos = [0]
    for i in ids:
        prefijos.append(prefijos[-1] | pruebas[i].funciones)
    sufijo = 0
    for k in reversed(range(len(ids))):
        i = ids[k]
        yield i, prefijos[k] | sufijo
        sufijo |= pruebas[i].funciones


def reparar(x, pruebas, presupuesto):
    tiempo = -evaluar(x, pruebas)[1]
    while tiempo > presupuesto:
        i = min(sin_cada(list(indices(x)), pruebas),
                key=lambda par: ((pruebas[par[0]].funciones & ~par[1]).bit_count()
                                 / pruebas[par[0]].segundos, par[0]))[0]
        x ^= 1 << i
        tiempo -= pruebas[i].segundos
    return x


def voraz(pruebas, presupuesto, fin, mejorar=True):
    x = union = tiempo = 0
    while perf_counter() < fin:
        candidatos = ((i, (p.funciones & ~union).bit_count() / p.segundos)
                      for i, p in enumerate(pruebas) if tiempo + p.segundos <= presupuesto)
        i, ganancia = max(candidatos, key=lambda par: par[1], default=(-1, 0))
        if ganancia <= 0:
            break
        x |= 1 << i
        union |= pruebas[i].funciones
        tiempo += pruebas[i].segundos
    individual = max((1 << i for i, p in enumerate(pruebas) if p.segundos <= presupuesto),
                     key=lambda y: evaluar(y, pruebas), default=0)
    x = max((x, individual), key=lambda y: evaluar(y, pruebas))
    while mejorar and perf_counter() < fin:
        puntuacion = evaluar(x, pruebas)
        tiempo = -puntuacion[1]
        mejor = x
        fuera = [i for i in range(len(pruebas)) if not (x >> i) & 1]
        for i, resto in sin_cada(list(indices(x)), pruebas):
            if perf_counter() >= fin:
                break
            for j in fuera:
                coste = tiempo - pruebas[i].segundos + pruebas[j].segundos
                if coste <= presupuesto:
                    valor = ((resto | pruebas[j].funciones).bit_count(), -coste)
                    if valor > puntuacion:
                        puntuacion, mejor = valor, x ^ (1 << i) ^ (1 << j)
        if mejor == x:
            break
        x = mejor
    return x


def genetico(pruebas, presupuesto, fin, semilla):
    """Algoritmo memético con cruce por bloques y optimización local presupuestada."""
    from bisect import bisect_right
    from itertools import combinations

    rng = random.Random(semilla)
    mejor = voraz(pruebas, presupuesto, fin)
    elite = evaluar(mejor, pruebas)

    # Componentes del grafo prueba-función, inferidas sin depender del ID o nombre.
    grupos = []
    for i,p in enumerate(pruebas):
        genes, cobertura = 1 << i, p.funciones
        separados = []
        for mascara, aspectos in grupos:
            if aspectos & p.funciones:
                genes |= mascara
                cobertura |= aspectos
            else:
                separados.append((mascara,aspectos))
        grupos = separados + [(genes,cobertura)]
    bloques = [g for g,_ in grupos]
    # Si todo está conectado, crear bloques de decisión; su ganancia se calcula
    # contra la cobertura exterior y se evalúa exactamente el solapamiento mutuo.
    if len(bloques) == 1:
        orden = list(range(len(pruebas)))
        rng.shuffle(orden)
        bloques = [sum(1 << i for i in orden[j:j+24]) for j in range(0,len(orden),24)]
    poblacion = {mejor: elite}

    def opciones(bloque, actual, margen, exterior):
        ids = list(indices(bloque))
        # Muestreo independiente de la etiqueta de la prueba para bloques grandes.
        if len(ids) > 28:
            ids = list(set(rng.sample(ids,28)) | set(indices(actual)))
        candidatos = {0, actual}
        for i in ids:
            bit = 1 << i
            candidatos.update((bit, actual ^ bit))
        candidatos.update((1 << i) | (1 << j) for i,j in combinations(ids,2))
        # Triples aleatorios amplían el vecindario sin enumerar todas las ternas.
        if len(ids) >= 3:
            for _ in range(36):
                candidatos.add(sum(1 << i for i in rng.sample(ids,3)))
        resultado = []
        for x in candidatos:
            union = coste = 0
            for i in indices(x):
                union |= pruebas[i].funciones
                coste += pruebas[i].segundos
            if coste <= margen:
                resultado.append((coste,(union & ~exterior).bit_count(),x,union & ~exterior))
        return resultado

    def mutar(x):
        if not bloques:
            return x
        pareja = rng.sample(bloques,min(2,len(bloques)))
        a,b = pareja if len(pareja)==2 else (pareja[0],0)
        fijo = x & ~(a | b)
        exterior = coste = 0
        for i in indices(fijo):
            exterior |= pruebas[i].funciones
            coste += pruebas[i].segundos
        margen = presupuesto - coste
        izq = opciones(a,x&a,margen,exterior)
        der = opciones(b,x&b,margen,exterior)
        # Con coberturas disjuntas, obtener la mejor opción asequible por búsqueda binaria.
        union_a = union_b = 0
        for item in izq:
            union_a |= item[3]
        for item in der:
            union_b |= item[3]
        optimo = evaluar(x,pruebas)
        elegido = x
        if not union_a & union_b:
            frontera, costos = [], []
            for item in sorted(der,key=lambda q:(q[0],-q[1])):
                if not frontera or item[1] > frontera[-1][1]:
                    frontera.append(item)
                    costos.append(item[0])
            for t,g,y,_ in izq:
                t2,g2,z,_ = frontera[bisect_right(costos,margen-t)-1]
                valor = (exterior.bit_count()+g+g2,-(coste+t+t2))
                if valor > optimo:
                    optimo,elegido = valor,fijo|y|z
        else:
            for t,_,y,c1 in izq:
                if perf_counter() >= fin:
                    break
                for t2,_,z,c2 in der:
                    if t+t2 <= margen:
                        valor = (exterior.bit_count()+(c1|c2).bit_count(),-(coste+t+t2))
                        if valor > optimo:
                            optimo,elegido = valor,fijo|y|z
        return elegido

    def torneo():
        return max(rng.sample(list(poblacion),min(3,len(poblacion))),key=poblacion.get)

    estancamiento = 0
    for paso in range(2000):
        if perf_counter() >= fin or estancamiento >= 240:
            break
        hijo = mejor if rng.random()<0.55 else torneo()
        if len(poblacion)>1 and rng.random()<0.8:
            donante = torneo()
            bloque = rng.choice(bloques)
            hijo = (hijo & ~bloque) | (donante & bloque)
            hijo = reparar(hijo,pruebas,presupuesto)
        if paso % 9 == 8:
            activos = list(indices(hijo))
            for i in rng.sample(activos,min(len(activos),2)):
                hijo ^= 1 << i
        hijo = mutar(hijo)
        valor = evaluar(hijo,pruebas)
        estancamiento += 1
        if valor > elite:
            mejor,elite,estancamiento = hijo,valor,0
        poblacion[hijo] = valor
        if len(poblacion)>24:
            protegidos = sorted(poblacion,key=poblacion.get,reverse=True)[:2]
            grupo = rng.sample([y for y in poblacion if y not in protegidos],4)
            del poblacion[min(grupo,key=poblacion.get)]
    return mejor


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pruebas", type=int, choices=[100, 500, 1000], default=None, help="Usar las primeras N filas (por defecto, todo el catálogo)")
    parser.add_argument("--evento", choices=EVENTOS, default="pr")
    parser.add_argument("--datos", type=Path, default=Path(__file__).with_name("pruebas_3d_v3.txt"))
    parser.add_argument("--semilla", type=int, default=10000, help="Semilla inicial del algoritmo genético")
    parser.add_argument("--segundos", type=float, default=1, help="Límite de búsqueda por ejecución")
    parser.add_argument("--corridas", type=int, default=1)
    parser.add_argument("--salida", help="Guardar catálogo y selecciones en JSON")
    parser.add_argument("--csv", help="Guardar resumen de corridas en CSV (ej. resultados_merge_100.csv)")
    args = parser.parse_args()

    if args.segundos <= 0 or args.corridas < 1:
        parser.error("Los segundos y las corridas deben ser positivos.")
    try:
        pruebas, ids_catalogo, funciones = leer_catalogo(args.datos)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    if args.pruebas and args.pruebas > len(pruebas):
        parser.error("El catálogo tiene menos pruebas de las solicitadas.")
    
    pruebas = pruebas[:args.pruebas]
    total = sum(p.segundos for p in pruebas)
    presupuesto = total * EVENTOS[args.evento] // 100
    print(f"{len(pruebas)} pruebas | {len(funciones)} aspectos | suite {total} s | presupuesto {presupuesto} s")
    
    resultados = []
    filas_csv = []

    def correr(nombre, algoritmo, semilla=None, *otros):
        inicio = perf_counter()
        if semilla is not None:
            x = algoritmo(pruebas, presupuesto, inicio + args.segundos, semilla, *otros)
        else:
            x = algoritmo(pruebas, presupuesto, inicio + args.segundos, *otros)
        elapsed = perf_counter() - inicio
        cobertura, negativo = evaluar(x, pruebas)
        assert -negativo <= presupuesto
        ids = [ids_catalogo[i] for i in indices(x)]

        # Estructura para el JSON de salida
        resultados.append(dict(metodo=nombre, cobertura=cobertura, tiempo_suite=-negativo,
                               segundos_busqueda=elapsed, seleccion=ids))

        # Estructura para el CSV de salida
        filas_csv.append(dict(metodo=nombre, semilla="" if semilla is None else semilla,
                              cobertura=cobertura, pruebas=len(ids), segundos_simulados=-negativo, 
                              segundos_busqueda=elapsed, id_seleccionados=" ".join(map(str, ids))))

        print(f"{nombre}: {cobertura}/{len(funciones)} | {len(ids)} pruebas | {-negativo} s simulados | {elapsed:.3f} s de búsqueda")
        return cobertura
    
    base = correr("Greedy + intercambio", voraz)
    valores = [correr(f"Genético {k+1}", genetico, args.semilla+k) for k in range(args.corridas)]

    print(f"Diferencia de cobertura (mediana del genético menos greedy): {statistics.median(valores)-base:+g}")
    victorias = sum(v > base for v in valores)
    empates = valores.count(base)
    print(f"Mejor cobertura: {max(valores)} | Victorias: {victorias} | Empates: {empates} | Derrotas: {len(valores)-victorias-empates}")
    
    if args.salida:
        with open(args.salida, "w", encoding="utf-8") as f:
            json.dump(dict(parametros={**vars(args), "datos": str(args.datos)}, presupuesto=presupuesto, funciones=funciones,
                           pruebas=[dict(id=ids_catalogo[i], tipo=p.tipo, segundos=p.segundos,
                                         funciones=list(indices(p.funciones))) for i,p in enumerate(pruebas)],
                           resultados=resultados), f, ensure_ascii=False)

    if args.csv:
        with open(args.csv, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=[
                "metodo", "semilla", "cobertura", "pruebas",
                "segundos_simulados", "segundos_busqueda", "id_seleccionados"
            ])
            writer.writeheader()
            writer.writerows(filas_csv)

if __name__ == "__main__":
    main()
