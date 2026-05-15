import os
import requests
from requests.auth import HTTPBasicAuth
from dotenv import load_dotenv
import re

load_dotenv()

JIRA_SERVER_URL = os.getenv("JIRA_SERVER_URL")
JIRA_USER_EMAIL = os.getenv("JIRA_USER_EMAIL")
JIRA_API_TOKEN = os.getenv("JIRA_API_TOKEN")

def extract_issue_key(issue_input):
    """Extrae el ID del issue (ej. PROJ-123) de una URL o del texto directo."""
    match = re.search(r'([A-Z]+-\d+)', issue_input.upper())
    if match:
        return match.group(1)
    return issue_input.upper()

def get_jira_issue(issue_input):
    """
    Obtiene los detalles relevantes de un issue de Jira.
    """
    issue_key = extract_issue_key(issue_input)
    if not JIRA_SERVER_URL or not JIRA_USER_EMAIL or not JIRA_API_TOKEN:
        raise ValueError("Credenciales de Jira no configuradas en el entorno.")

    url = f"{JIRA_SERVER_URL}/rest/api/2/issue/{issue_key}"
    auth = HTTPBasicAuth(JIRA_USER_EMAIL, JIRA_API_TOKEN)
    headers = {"Accept": "application/json"}

    response = requests.get(url, headers=headers, auth=auth)
    
    if response.status_code != 200:
        raise Exception(f"Error al obtener ticket de Jira: {response.status_code} - {response.text}")
        
    data = response.json()
    fields = data.get("fields", {})
    
    titulo = fields.get("summary", "")
    descripcion = fields.get("description", "")
    if not isinstance(descripcion, str):
        descripcion = str(descripcion) if descripcion else ""
        
    tipo_incidencia = fields.get("issuetype", {}).get("name", "Desconocido")
    
    componentes_list = fields.get("components", [])
    if componentes_list:
        componentes = ", ".join([c.get("name", "") for c in componentes_list])
    else:
        componentes = "Sin componentes"
        
    return {
        "id_jira": issue_key,
        "titulo": titulo,
        "descripcion_limpia": descripcion,
        "tipo_incidencia": tipo_incidencia,
        "componentes": componentes
    }
