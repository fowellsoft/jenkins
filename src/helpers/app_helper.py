import json


from typing import Any, Dict, List
from helpers.jenkins_client import JenkinsClient, load_config


def getActiveList(client: JenkinsClient, activeType: str, environment: str = 'ci') -> List[Dict[str, Any]]:

    # Cargar configuración
    jenkins_cfg = load_config()
    
    # Construir la ruta: scheduleId\appName + activeTyp
    schedule_id = jenkins_cfg.get('scheduleId', 'CI')
    app_name = jenkins_cfg.get('appName', 'FUTR')
    
    # Concatenar: CI\FUTR{activeTyp}
    path = f"job/{schedule_id}/job/{app_name}/job/{activeType}/job/branches/api/json?tree=jobs[name,color,url]"
    
    # Obtener subjobs
    result = client.api(path)
        
    activeList = [
        {"name": job["name"], "url": job["url"]}
        for job in result.get('jobs', [])
        # Filtra los que el "name" empiece por el 
        if job.get("name").startswith(activeType.replace("-node", "")) 
    ]

    return activeList


def getLastestComplitaion(client: JenkinsClient, active: Dict[str, str], environment: str = 'ci') -> str:

    jenkins_cfg = load_config()

    # Recuperamos los jobs y nos quedamos con el que cumpla el filtro especificado (contiene "2604" en el nombre)
    result = client.api(active["url"] + "api/json?tree=jobs[name,color,url]")
    vc_jobs = [
        job for job in result.get('jobs', [])
        if jenkins_cfg.get('currentVersion', '') in job.get("name", "")
    ]

    urlCompliation = None

    if vc_jobs:
        # A partir del primer elemento de la lista vc_jobs accedemos al job y nos quedamos con la última compilación exitosa
        resultBanch = client.api(vc_jobs[0]["url"] + "api/json?tree=lastSuccessfulBuild[number,url]")

        # Comprobamos que la compilación exitosa existe devolvermos la URL en la salida de la función
        if resultBanch.get("lastSuccessfulBuild"):
            #print(f"  Última compilación exitosa: {resultBanch['lastSuccessfulBuild']['url']}")
            urlCompliation = resultBanch['lastSuccessfulBuild']['url']

    return urlCompliation

def getMidEnvio(client: JenkinsClient, compilationPath: str) -> tuple[str, str]:

    # A partir de la URL de la compilación recuperamos el log entero de la compilación
    logComplete = client.api(compilationPath + "logText/progressiveText?start=0")

    midEnvio = None
    nomEnvio = None

    if(logComplete):
        # Buscamos en el log la línea que contiene "MID_ENVIO" y extraemos su valor
        for line in logComplete.splitlines():
            if "MidEnvio" in line:
                midEnvioLine = line.split("MidEnvio:")[-1].strip()

                start = midEnvioLine.find('{')
                end = midEnvioLine.rfind('}')
                json_text = midEnvioLine[start:end+1]

                # 3. Convierte a dict
                data = json.loads(json_text)

                # 4. Obtiene MidEnvio
                midEnvio = data["MidEnvio"]
                nomEnvio = data["NomEnvio"]

    return midEnvio, nomEnvio
    