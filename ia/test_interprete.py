from ia.prompts import construir_prompt
from ia.ia_client import generar_informe


# 1. INFORMACIÓN EMPRESARIAL

empresa = {
    "nombre": "Moda Urbana",
    "rubro": "Comercio minorista",
    "trabajadores": 5,
    "ventas_mensuales": 4500000,
    "presupuesto_contratacion": 350000,
    "canales_venta": [
        "Tienda física",
        "Instagram"
    ]
}


# 2. DIAGNÓSTICO EMPRESARIAL

diagnostico = {
    "debilidades": [
        {
            "problema": "Baja presencia digital",
            "evidencia": "2 publicaciones mensuales",
            "area": "Marketing"
        },
        {
            "problema": "Falta de seguimiento comercial",
            "evidencia": "No existe registro de consultas",
            "area": "Ventas"
        }
    ]
}


# 3. PERFILES LABORALES RECOMENDADOS

perfiles_recomendados = [
    {
        "cargo": "Asistente de marketing digital junior",
        "competencias": [
            "Gestión de redes sociales",
            "Creación de contenido",
            "Marketing digital",
            "Análisis de métricas"
        ],
        "funciones": [
            "Planificar contenido",
            "Gestionar publicaciones",
            "Medir resultados de campañas"
        ],
        "necesidad": "Baja presencia digital"
    }
]


# 4. SIMULACIÓN DE CONTRATACIÓN

simulacion = {
    "modalidad": "Jornada parcial",
    "horas_semanales": 15,
    "presupuesto_disponible": 350000,
    "proyecciones": {
        "30_dias": {
            "objetivo": "Implementar calendario de contenido"
        },
        "60_dias": {
            "objetivo": "Medir alcance y consultas comerciales"
        },
        "90_dias": {
            "objetivo": "Evaluar conversiones y rentabilidad"
        }
    }
}


# 5. TALENTO COMPARTIDO

talento_compartido = [
    {
        "empresa": "Moda Urbana",
        "perfil": "Asistente de marketing digital junior",
        "horas_semanales": 15
    },
    {
        "empresa": "Cafetería Central",
        "perfil": "Asistente de marketing digital junior",
        "horas_semanales": 10
    },
    {
        "empresa": "Tienda Online Sur",
        "perfil": "Asistente de marketing digital junior",
        "horas_semanales": 15
    }
]


# 6. EJECUCIÓN DEL INTÉRPRETE

def main():

    print("Construyendo prompt...")

    prompt = construir_prompt(
        empresa,
        diagnostico,
        perfiles_recomendados,
        simulacion,
        talento_compartido
    )

    print("Generando informe con IA...")

    informe = generar_informe(prompt)

    print("\n========== INFORME EMPRESARIAL ==========\n")

    print(informe)


if __name__ == "__main__":
    main()