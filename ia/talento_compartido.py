def agrupar_por_perfil(empresas):

    grupos = {}

    for empresa in empresas:

        perfil = empresa["perfil"]

        if perfil not in grupos:
            grupos[perfil] = []

        grupos[perfil].append(empresa)

    return gruposge