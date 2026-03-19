import pandas as pd
from typing import Dict, List
from helpers.model import CompilationDTO

''' Módulo encargado de generar el excel a partir de los datos informados '''

def generate_excel(path: str,
                   resultActiveByTypeList: List[Dict[str, List[CompilationDTO]]]) -> bool:
    
    data = []

    # Recorremos la lista de entrada construyendo la tabla para por último insetar en la excel
    for resultActiveType in resultActiveByTypeList:
        
        activeType: str = next(iter(resultActiveType))
        activeList: List[CompilationDTO] = resultActiveType[activeType]

        if activeList:
            for active in activeList:

                # Crea una tabla pandas a partir del objeto CompilationDTO
                data.append({ "activeType": activeType,
                              "midEnvio": active.midEnvio,
                              "active": active.active,
                              "compilationName": active.compilationName }) 
                
    # 1) Crear DataFrame con pandas
    df = pd.DataFrame(data)

    # Creamos un diccionario de mapeo: {"Nombre_Actual": "Nuevo_Nombre"}
    cabeceras = {   "activeType": "Tipo de Activo",
                    "midEnvio": "ID de Envío",
                    "active": "Nombre del activo",
                    "compilationName": "Nombre de la compilación" }
    
    df.rename(columns=cabeceras, inplace=True)

    with pd.ExcelWriter(path, engine='xlsxwriter') as writer:
        df.to_excel(writer, index=False, sheet_name='Datos')
    
    workbook  = writer.book
    worksheet = writer.sheets['Datos']

    # Definir un formato para la cabecera: Negrita, fondo azul, texto blanco
    header_format = workbook.add_format({
        'bold': True,
        'text_wrap': True,
        'valign': 'top',
        'fg_color': '#1F4E78',
        'font_color': 'white',
        'border': 1
    })

    # Aplicar el formato manualmente a las cabeceras
    for col_num, value in enumerate(df.columns.values):
        worksheet.write(0, col_num, value, header_format)
    
   

    
