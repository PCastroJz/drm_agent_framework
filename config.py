# config.py
import os
import httpx
from dotenv import load_dotenv
from autogen_ext.models.openai import OpenAIChatCompletionClient

# Cargar variables de entorno desde el archivo .env
load_dotenv()

def get_llm_client() -> OpenAIChatCompletionClient:
    """
    Inicializa y retorna el cliente de LLM utilizando la API moderna de AutoGen,
    configurado para los servicios de IA de Genius Coppel mediante un cliente HTTP personalizado.
    """
    
    # Obtener las variables de entorno configuradas en el .env
    base_url = os.getenv("GENIUS_BASE_URL", "https://api.genius.coppel.services/v1")
    api_key = os.getenv("GENIUS_API_KEY")
    
    if not api_key:
        raise ValueError("Error: No se encontró la variable GENIUS_API_KEY en el entorno o archivo .env")

    # Configuración del cliente HTTP asíncrono para bypass de proxy/certificados SSL internos de Coppel
    cliente_http = httpx.AsyncClient(
        verify=False,    # Desactiva verificación SSL estricta para la red de Coppel si es necesario
        timeout=180.0    # Timeout extendido a 3 minutos para procesar contratos pesados
    )
    
    # Instanciación estricta usando parámetros nombrados (Requerido en AutoGen v0.4+)
    model_client = OpenAIChatCompletionClient(
        model="claude-sonnet-4-6",
        http_client=cliente_http,
        base_url=base_url,
        api_key=api_key,
        temperature=0.1,  # Temperatura baja para asegurar coherencia y precisión en la generación de código
        model_info={
            "vision": False, 
            "function_calling": True, 
            "json_output": True, 
            "structured_output": True, 
            "family": "unknown"
        }
    )
    
    return model_client