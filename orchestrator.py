# orchestrator.py
import asyncio
import os
import json
import re
from autogen_agentchat.messages import TextMessage
from document_parser import DocumentParser
from agents import (
    create_interpreter_agent,
    create_java_architect_agent,
    create_planner_agent,
    create_config_agent,
    create_dto_agent,
    create_logging_agent,
    create_service_controller_mapper_agent
)

class APIContractOrchestrator:
    """Orquestador compatible con AutoGen v0.4+ para analizar contratos con HITL, persistencia y generación de cascada."""

    def __init__(self):
        print("[Orchestrator] Inicializando agentes del sistema de contratos...")
        self.interpreter = create_interpreter_agent()
        self.output_dir = "generados"
        self.src_output_dir = "generados/codigo_fuente"
        
        # Instanciar el equipo de agentes especialistas
        self.planner = create_planner_agent()
        self.config_agent = create_config_agent()
        self.dto_agent = create_dto_agent()
        self.logging_agent = create_logging_agent()
        self.dev_agent = create_service_controller_mapper_agent()

        if not os.path.exists(self.src_output_dir):
            os.makedirs(self.src_output_dir)

    def _extract_api_name(self, json_content: str) -> str:
        """Intenta extraer el campo 'api_name' del JSON generado para usarlo como nombre de archivo."""
        try:
            clean_text = re.sub(r'```json\s*|```', '', json_content).strip()
            data = json.loads(clean_text)
            name = data.get("api_name", "api-contract-output")
            return name
        except Exception:
            match = re.search(r'"api_name"\s*:\s*"([^"]+)"', json_content)
            if match:
                return match.group(1)
            return "api-contract-output"

    def save_output_file(self, content: str) -> str:
        """Guarda la respuesta en un archivo JSON en la carpeta 'generados'."""
        api_name = self._extract_api_name(content)
        safe_name = re.sub(r'[\\/*?:"<>|]', "", api_name)
        file_name = f"{safe_name}.json"
        full_path = os.path.join(self.output_dir, file_name)
        
        try:
            clean_content = content.replace("```json", "").replace("```", "").strip()
            parsed_json = json.loads(clean_content)
            with open(full_path, "w", encoding="utf-8") as f:
                json.dump(parsed_json, f, indent=2, ensure_ascii=False)
        except Exception:
            with open(full_path, "w", encoding="utf-8") as f:
                f.write(content)
                
        return full_path

    def _load_blueprint_template(self) -> dict:
        """Busca y carga el Blueprint de referencia generado previamente por el JavaArchitectAgent."""
        try:
            for file in os.listdir(self.output_dir):
                if file.startswith("blueprint-") and file.endswith(".json"):
                    path = os.path.join(self.output_dir, file)
                    with open(path, "r", encoding="utf-8") as f:
                        print(f"[Orchestrator] Cargando Blueprint de Referencia Coppel: '{file}'")
                        return json.load(f)
        except Exception as e:
            print(f"[Orchestrator] Error leyendo blueprint de referencia: {e}")
        return {}

    async def run_flow_async(self, file_path: str) -> str:
        # 1. Procesar documento físico a Markdown
        print(f"\n[Orchestrator] Leyendo y parseando el contrato: {file_path}...")
        try:
            markdown_content = DocumentParser.convert_to_markdown(file_path)
            print("[Orchestrator] Conversión a Markdown exitosa.")
        except Exception as e:
            return f"Error al leer el archivo: {str(e)}"

        print("\n" + "="*80)
        print(" INICIANDO CONEXIÓN CON GENIUS COPPEL SERVICES... (Espera un momento)")
        print("="*80 + "\n")

        prompt_inicial = (
            "Por favor, analiza el siguiente contrato y estructúralo en el JSON estándar de Coppel:\n\n"
            f"{markdown_content}"
        )
        
        try:
            print("[Orchestrator] [INFO] Enviando petición a Claude Sonnet en la red Coppel...")
            start_time = asyncio.get_event_loop().time()
            
            response = await self.interpreter.on_messages(
                messages=[TextMessage(content=prompt_inicial, source="user")],
                cancellation_token=None
            )
            
            end_time = asyncio.get_event_loop().time()
            print(f"[Orchestrator] [INFO] Respuesta recibida en {end_time - start_time:.2f} segundos.")
            
        except Exception as err:
            print(f"\n[Orchestrator] [ERROR] Falló la comunicación con el servicio Genius de Coppel.")
            print(f"Detalle del error: {err}")
            return f"ERROR_CONEXION: {err}"
        
        current_proposal = response.chat_message.content if hasattr(response, 'chat_message') else response.inner_messages[-1].content
        print("\n--- [BORRADOR INICIAL GENERADO POR AGENTE] ---")
        print(current_proposal)
        print("-" * 46 + "\n")

        temp_path = self.save_output_file(current_proposal)
        print(f"[Orchestrator] Borrador preliminar guardado en: {temp_path}\n")

        # 2. Bucle interactivo de retroalimentación humana (HITL)
        while True:
            user_feedback = input("Tu Feedback (o escribe 'APROBADO'): ").strip()
            
            if user_feedback.upper() == "APROBADO":
                print("\n[Orchestrator] Cambios aprobados por el usuario. Finalizando Contrato...")
                final_path = self.save_output_file(current_proposal)
                print(f"[Sistema] ¡Contrato final exitosamente guardado en: {final_path}!")
                break
                
            print("\n[Orchestrator] Enviando correcciones al Agente...")
            try:
                response = await self.interpreter.on_messages(
                    messages=[TextMessage(content=f"Aplica estas correcciones al JSON anterior: {user_feedback}", source="user")],
                    cancellation_token=None
                )
                current_proposal = response.chat_message.content if hasattr(response, 'chat_message') else response.inner_messages[-1].content
                print("\n--- [NUEVA VERSIÓN DEL JSON AJUSTADA] ---")
                print(current_proposal)
                print("-" * 46 + "\n")
                
                temp_path = self.save_output_file(current_proposal)
                print(f"[Orchestrator] Archivo local actualizado en: {temp_path}\n")
                
            except Exception as err:
                print(f"[Orchestrator] Error aplicando correcciones: {err}")

        # FASE 3: Cascada Automática con el Equipo Multi-Agente
        blueprint_data = self._load_blueprint_template()
        if not blueprint_data:
            print("\n[Orchestrator] [INFO] No se encontró ningún blueprint de arquitectura pre-escaneado en 'generados/'. Se omitirá la generación del flujo de desarrollo.")
            return current_proposal

        print("\n" + "="*80)
        print(" [CASCADA] INICIANDO ORQUESTACIÓN DEL EQUIPO DE DESARROLLO MULTI-AGENTE")
        print("="*80 + "\n")

        # 1. El Planner arma el Workflow de Necesidades
        print("[Cascada] 1/5 -> WorkflowPlannerAgent diseñando el roadmap...")
        planner_prompt = f"Contrato Aprobado:\n{current_proposal}\n\nBlueprint de Arquitectura de Referencia (Coppel):\n{json.dumps(blueprint_data, indent=2)}"
        planner_res = await self.planner.on_messages([TextMessage(content=planner_prompt, source="user")], None)
        workflow_plan = planner_res.chat_message.content
        
        # Guardar Workflow Plan
        with open(os.path.join(self.src_output_dir, "WORKFLOW_PLAN.txt"), "w", encoding="utf-8") as f:
            f.write(workflow_plan)

        # Preparamos el contexto común para los sub-agentes especialistas
        common_context = f"Plan de Trabajo:\n{workflow_plan}\n\nBlueprint de Referencia Coppel:\n{json.dumps(blueprint_data)}"

        # Ejecutamos a los especialistas de forma paralela/secuencial
        print("[Cascada] 2/5 -> ConfigArchitectAgent generando configuraciones (yml/POM)...")
        res_config = await self.config_agent.on_messages([TextMessage(content=f"Genera pom.xml y application.yml:\n{common_context}", source="user")], None)
        
        print("[Cascada] 3/5 -> DtoArchitectAgent modelando las clases DTO...")
        res_dto = await self.dto_agent.on_messages([TextMessage(content=f"Genera las clases DTO en Java:\n{common_context}", source="user")], None)
        
        print("[Cascada] 4/5 -> CustomLoggingAgent configurando la observabilidad y logs estándar...")
        res_log = await self.logging_agent.on_messages([TextMessage(content=f"Genera la configuración y clases de logs basándote en la estructura de logs del template:\n{common_context}", source="user")], None)
        
        print("[Cascada] 5/5 -> ServiceControllerMapperAgent escribiendo controladores, mappers y lógica de negocio...")
        res_dev = await self.dev_agent.on_messages([TextMessage(content=f"Genera el Controller, Mapper y Service impl:\n{common_context}", source="user")], None)

        # Guardar código resultante estructurado en la carpeta generados/codigo_fuente/
        self._write_code_output("POM_Y_YML.txt", res_config.chat_message.content)
        self._write_code_output("DTOS_JAVA.txt", res_dto.chat_message.content)
        self._write_code_output("OBSERVABILIDAD_Y_LOGS.txt", res_log.chat_message.content)
        self._write_code_output("LOGICA_NEGOCIO_Y_REST.txt", res_dev.chat_message.content)

        print("\n" + "="*80)
        print(" ¡DESARROLLO COMPLETO CREADO POR EL EQUIPO MULTI-AGENTE!")
        print(f" Los entregables han sido guardados en: '{self.src_output_dir}/'")
        print("="*80 + "\n")

        return current_proposal

    def _write_code_output(self, file_name: str, content: str):
        path = os.path.join(self.src_output_dir, file_name)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)


class JavaProjectOrchestrator:
    """Orquestador compatible con AutoGen v0.4+ para analizar código de microservicios con HITL."""

    def __init__(self):
        print("[Orchestrator] Inicializando el Agente Arquitecto Java...")
        self.java_agent = create_java_architect_agent()
        self.output_dir = "generados"
        
        # Crear la carpeta 'generados' si no existe
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)

    def _save_file(self, content: str, project_name: str) -> str:
        safe_name = re.sub(r'[\\/*?:"<>|]', "", project_name)
        file_name = f"blueprint-{safe_name}.json"
        full_path = os.path.join(self.output_dir, file_name)
        
        try:
            clean_content = content.replace("```json", "").replace("```", "").strip()
            parsed_json = json.loads(clean_content)
            with open(full_path, "w", encoding="utf-8") as f:
                json.dump(parsed_json, f, indent=2, ensure_ascii=False)
        except Exception:
            with open(full_path, "w", encoding="utf-8") as f:
                f.write(content)
        return full_path

    async def analyze_project_async(self, root_dir: str) -> str:
        # 1. Escanear recursivamente el código fuente y configs
        scan_data = DocumentParser.scan_springboot_project(root_dir)
        project_name = os.path.basename(os.path.normpath(root_dir))
        
        print("\n" + "="*80)
        print(f" ENVIANDO ESTRUCTURA DE {project_name.upper()} A GENIUS COPPEL SERVICES... (Espera un momento)")
        print("="*80 + "\n")

        # Serializamos los datos de estructura de manera compacta para el prompt
        prompt_input = (
            f"Analiza la estructura del siguiente microservicio de Spring Boot '{project_name}':\n\n"
            f"--- ESTRUCTURA DE DIRECTORIOS ---\n{json.dumps(scan_data['project_structure'], indent=2)}\n\n"
            f"--- CONTENIDO DE ARCHIVOS CLAVE ---\n"
        )
        
        for file_path, content in scan_data['key_files_content'].items():
            prompt_input += f"\n\n=== Archivo: {file_path} ===\n{content}"

        # 2. Consultar al agente
        try:
            start_time = asyncio.get_event_loop().time()
            response = await self.java_agent.on_messages(
                messages=[TextMessage(content=prompt_input, source="user")],
                cancellation_token=None
            )
            end_time = asyncio.get_event_loop().time()
            print(f"[Orchestrator] [INFO] Análisis estructural completado en {end_time - start_time:.2f} segundos.")
        except Exception as err:
            print(f"[Orchestrator] [ERROR] Falló la llamada al agente JavaArchitectAgent: {err}")
            return f"ERROR_CONEXION: {err}"

        current_proposal = response.chat_message.content if hasattr(response, 'chat_message') else response.inner_messages[-1].content
        print("\n--- [DISEÑO ARQUITECTÓNICO GENERADO POR AGENTE] ---")
        print(current_proposal)
        print("-" * 46 + "\n")

        temp_path = self._save_file(current_proposal, project_name)
        print(f"[Orchestrator] Proyecto pre-guardado en: {temp_path}\n")

        # 3. Bucle interactivo de retroalimentación humana (HITL)
        while True:
            user_feedback = input("¿Deseas agregar especificaciones a la arquitectura? (Escribe tu retroalimentación o 'APROBADO'): ").strip()
            
            if user_feedback.upper() == "APROBADO":
                final_path = self._save_file(current_proposal, project_name)
                print(f"[Sistema] ¡Arquitectura consolidada y guardada en: {final_path}!")
                break
                
            print("\n[Orchestrator] Solicitando ajustes de diseño al Agente...")
            try:
                response = await self.java_agent.on_messages(
                    messages=[TextMessage(content=f"Ajusta el JSON del Blueprint bajo estas observaciones del Arquitecto Coppel: {user_feedback}", source="user")],
                    cancellation_token=None
                )
                current_proposal = response.chat_message.content if hasattr(response, 'chat_message') else response.inner_messages[-1].content
                print("\n--- [DISEÑO ARQUITECTÓNICO AJUSTADO] ---")
                print(current_proposal)
                print("-" * 46 + "\n")
                
                temp_path = self._save_file(current_proposal, project_name)
                print(f"[Orchestrator] Archivo actualizado en: {temp_path}\n")
            except Exception as err:
                print(f"[Orchestrator] Error en la reevaluación: {err}")

        return current_proposal