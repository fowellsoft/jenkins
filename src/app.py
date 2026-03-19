
from typing import Dict, List
from helpers.excel_maker import generate_excel
from helpers.jenkins_client import create_client, load_config, setup_logging
from helpers.app_helper import getActiveList, getLastestComplitaion, getMidEnvio
from helpers.model import CompilationDTO

# ENVIRONMENT: str = 'CI'
ENVIRONMENT: str = 'release'

def main():
    # load configuration and set logging level
    cfgJenkins = load_config("config/config.yaml")
    setup_logging(cfgJenkins.get("log_level", "INFO"))

    # crear cliente y forzar login (comprueba credenciales y obtiene crumb)
    client = create_client(cfgJenkins)
    try:
        client.login()
    except Exception as e:
        print('Error en login de Jenkins:', e)
        return

    # Ejemplos de uso:
    me = client.me()
    print("Autenticado como:", me.get("fullName") or cfgJenkins["username"])

    # Obtener lista de tipos activos de la configuración
    active_types = cfgJenkins.get('activeTypeList', [])
    
    resultActiveByTypeList: List[Dict[str, List[CompilationDTO]]] = []

    # Recorrer cada tipo activo y obtener sus subjobs
    for active_type in active_types:
        print(f"\nObteniendo activos para: {active_type}")
        try:

            activeList = getActiveList(client, active_type, ENVIRONMENT)
            resultList: List[CompilationDTO] = []

            for active in activeList:
                
                compilationPath = getLastestComplitaion(client, active, ENVIRONMENT)
                if compilationPath:
                    midEnvio, nomEnvio = getMidEnvio(client, compilationPath)
                    if(midEnvio and nomEnvio):

                        compilationDTO = CompilationDTO(midEnvio=midEnvio, 
                                                        compilationName=nomEnvio, 
                                                        active=active.get("name"))
                        resultList.append(compilationDTO)

                        jsonData = { "midEnvio": midEnvio, "active": active.get("name"), "nomEnvio": nomEnvio }
                        print(f"{jsonData}")

            resultActiveByTypeList.append({active_type: resultList})

        except Exception as e:
            print(f"  Error al obtener subjobs: {e}")

    # Generar el excel con los resultados obtenidos
    if(any(resultActiveByTypeList)):
        generate_excel("results/resultados.xlsx", resultActiveByTypeList) 

    
    


if __name__ == "__main__":
    main()
