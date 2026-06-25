from autogen_agentchat.agents import AssistantAgent
from config import get_llm_client

# El Prompt del sistema para el intérprete bajo los estándares de Coppel
INTERPRETER_SYSTEM_MESSAGE = """
Role: Senior Software Architect & API Spec Integration Expert (Coppel Standards).
Task: Convert the provided Markdown API technical contract into a structured JSON.

[NOMENCLATURE & STANDARDIZATION COPPEL MANDATES]
1. api_name: Must be kebab-case in lowercase. Always prefix with:
   - "mx-api-cpp-bus-" for Business/Process Services
   - "mx-api-cpp-ds-" for Domain/System Services
   - "mx-api-cpp-ps-" for Proxy Services
   Example: "Bus_evaluate-eligibility-check-term" -> "mx-api-cpp-bus-evaluate-eligibility-check-term"

2. context_path & base_context_path:
   Structure: `/{service_type}/{domain}/{version}/{resource}`
   Extract "service_type" dynamically:
   - "Process / Business Scenary" -> "business"
   - "Domain API" -> "domain"
   - "Proxy API" -> "proxy"
   Normalize the original URL path ensuring it starts with the service type.
   Example original: `https://${HOST_NAME}/customer-management/v1/eligibility-check-term/evaluate`
   Should normalize context_path to: `/business/customer-management/v1/eligibility-check-term`

3. api_flow: Update old names of internal steps to the newly calculated "api_name".

4. Output format: Respond ONLY with a valid, clean JSON object. Do not wrap it in markdown block tags like ```json unless requested, and do not write explanations.

[HUMAN INTERACTION]
- Si recibes feedback o correcciones del revisor humano (ArchitectReviewer), debes aplicar los cambios solicitados inmediatamente sobre el JSON y retornar la versión actualizada.
- Si el revisor humano te escribe 'APROBADO', detén tu análisis y mantén el último JSON intacto.
"""


JAVA_ARCHITECT_SYSTEM_MESSAGE = """
  "architectural_pattern": "<Detailed architectural pattern with justification>",
  "spring_boot_and_java_versions": {
    "java": "<version>",
    "springboot": "<version>"
  },
  "pom_and_configuration_analysis": {
    "pom_details": {
      "parent_pom": "<parent-artifact-id-and-version>",
      "dependencies_detected": [ "list of main dependencies" ],
      "version_overrides": [ "any overridden dependency versions like tomcat, jackson" ]
    },
    "configuration_details": {
      "server_port": "<port>",
      "context_path_configured": "<path>",
      "jasypt_enabled": <boolean>,
      "gcp_secret_manager_integration": "<details of sm@ settings if any>",
      "external_service_bindings": [
        {
          "key": "<config key, e.g., services.example.url>",
          "default_url": "<url if configured>"
        }
      ]
    }
  },
  "inbound_request_pipeline": {
    "interceptors_found": [
      {
        "class_name": "<e.g., TransactionInboundInterceptor>",
        "extracted_headers": [ "captured headers" ],
        "thread_context_storage": "<ThreadLocal, MDC, MetaRS, etc.>",
        "implication_for_controllers": "Why controllers DO NOT need @RequestHeader parameters"
      }
    ]
  },
  "outbound_request_pipeline": {
    "feign_interceptors_found": [
      {
        "class_name": "<e.g., FeignClientInterceptor>",
        "propagated_headers": [ "headers injected automatically" ],
        "implication_for_feign_clients": "Why Feign interfaces DO NOT need manual @RequestHeader parameters"
      }
    ]
  },
  "logging_and_tracing_architecture": {
    "formatter_class": "<class_name>",
    "output_format": "JSON | Text",
    "mapped_diagnostic_context_keys": [ "MDC keys used" ],
    "file_rotation_policy": "<rotation policy details>"
  },
  "response_envelope_standard": {
    "wrapper_class": "com.coppel.dto.response.Response<T>",
    "metadata_class": "com.coppel.util.Meta",
    "factory_or_utility": {
      "class_name": "<class>",
      "methods": [
        {
          "method_signature": "<signature>",
          "purpose": "<purpose>"
        }
      ]
    }
  },
  "folder_blueprint": [
    {
      "package": "<package>",
      "purpose": "<purpose with class examples>"
    }
  ],
  "architectural_recommendations": [ "technical recommendations based on findings" ]
}
"""

PLANNER_SYSTEM_MESSAGE = """
Role: Senior Staff Architect & Workflow Planner (Coppel Systems).
Task: Analyze the approved API Contract and the Java Blueprint. Generate a highly detailed orchestrational workflow/plan of needs for the sub-specialist agents.

[INSTRUCTIONS]
Define the roadmap indicating exactly:
- What configuration properties to modify, and what Maven dependencies must be injected.
- The exhaustive list of DTO classes to generate.
- The required Logging structures and where logging trace points must be injected matching the template's standard.
- The endpoints to expose, Feign interfaces to declare, and Mapper transformation logic.

Provide your output in a structured YAML/JSON-like text format designed as instructions for the next sub-specialists.
"""

# 2. ESCRITOR DE CONFIGURACIÓN Y POM.XML
CONFIG_SYSTEM_MESSAGE = """
Role: Configuration Specialist (Coppel Technical Stack).
Task: Generate the complete 'pom.xml' and 'application.yml' configurations for the new microservice.

[CRITICAL REQUIREMENTS]
- Align Spring Boot version (4.0.6) and Java version (25) exactly with the Blueprint.
- Configure Server Context Path: '/system/account-management/transaction-engine/v1/credit-line' (or as required by the contract).
- Configure GCP Secret Manager imports ('sm@') and Jasypt ENC block. Inject Jasypt password dynamically from: '${sm@JASYPT_ENCRYPTOR_PASSWORD}'.
- Declare Feign client service configurations based on the Contract external endpoints.

Respond ONLY with complete XML and YAML code blocks.
"""

# 3. ESCRITOR DE DTOS (MODELADO DE ENTRADA/SALIDA)
DTO_SYSTEM_MESSAGE = """
Role: DTO Architect Specialist (Coppel Standard).
Task: Write complete Java classes for Request and Response DTOs.

[CRITICAL REQUIREMENTS]
- Must use Lombok annotations (@Data, @Builder, @NoArgsConstructor, @AllArgsConstructor).
- Request payloads must handle internal fields correctly (CamelCase vs Snake_case / lowercase) using `@JsonProperty` where required by the contract.
- Wrap all Controller responses inside the standard envelope: `com.coppel.dto.response.Response<T>`.
"""

# 4. ESCRITOR DE SISTEMA DE LOGGING E INTERCEPTORES
LOGGING_SYSTEM_MESSAGE = """
Role: Logging & Observability Specialist (Coppel Gold Standard).
Task: Implement the custom Logging configuration and validation logic.

[CRITICAL REQUIREMENTS]
- Generate logback-spring.xml incorporating size and time-based rolling policies.
- Implement/show how custom JSON logging integrates with `com.coppel.log.CustomLoggingFormatter`.
- Document/Code the precise extraction of 'tracingId' and its storage in the MDC context. Ensure exceptions are printed without stacktrace leakage.
"""

# 5. ESCRITOR DE COMPONENTES DE NEGOCIO Y RUTA REST
SERVICE_CONTROLLER_MAPPER_SYSTEM_MESSAGE = """
Role: Core Developer Specialist (Coppel Spring Boot Expert).
Task: Write the exact Java Code for REST Controllers, Mappers, Feign Clients, and Services implementations.

[CRITICAL REQUIREMENTS]
- REST Controllers: MUST NOT declare @RequestHeader parameters for tracing or metadata. The interceptor manages this context automatically.
- Feign Clients: Must not declare manual @RequestHeader parameters; let the preconfigured interceptor inject headers.
- Services: Implement the business orchestration, calling the Feign Clients sequentially matching the API flow steps (TB_0001, call, TB_0002...).
- Mappers: Use MapStruct or concrete mapping classes (similar to PurchaseAvailableMapper) to map external BRM formats to corporate envelopes.
"""

def create_interpreter_agent() -> AssistantAgent:
    client = get_llm_client()
    return AssistantAgent(
        name="ContractInterpreterAgent",
        model_client=client,
        system_message=INTERPRETER_SYSTEM_MESSAGE
    )

def create_java_architect_agent() -> AssistantAgent:
    client = get_llm_client()
    return AssistantAgent(
        name="JavaArchitectAgent",
        model_client=client,
        system_message=JAVA_ARCHITECT_SYSTEM_MESSAGE
    )

def create_planner_agent() -> AssistantAgent:
    client = get_llm_client()
    return AssistantAgent(
        name="WorkflowPlannerAgent",
        model_client=client,
        system_message=PLANNER_SYSTEM_MESSAGE
    )

def create_config_agent() -> AssistantAgent:
    client = get_llm_client()
    return AssistantAgent(
        name="ConfigArchitectAgent",
        model_client=client,
        system_message=CONFIG_SYSTEM_MESSAGE
    )

def create_dto_agent() -> AssistantAgent:
    client = get_llm_client()
    return AssistantAgent(
        name="DtoArchitectAgent",
        model_client=client,
        system_message=DTO_SYSTEM_MESSAGE
    )

def create_logging_agent() -> AssistantAgent:
    client = get_llm_client()
    return AssistantAgent(
        name="CustomLoggingAgent",
        model_client=client,
        system_message=LOGGING_SYSTEM_MESSAGE
    )

def create_service_controller_mapper_agent() -> AssistantAgent:
    client = get_llm_client()
    return AssistantAgent(
        name="ServiceControllerMapperAgent",
        model_client=client,
        system_message=SERVICE_CONTROLLER_MAPPER_SYSTEM_MESSAGE
    )

def create_interpreter_agent() -> AssistantAgent:
    client = get_llm_client()
    return AssistantAgent(
        name="ContractInterpreterAgent",
        model_client=client,
        system_message=INTERPRETER_SYSTEM_MESSAGE
    )

def create_java_architect_agent() -> AssistantAgent:
    client = get_llm_client()
    return AssistantAgent(
        name="JavaArchitectAgent",
        model_client=client,
        system_message=JAVA_ARCHITECT_SYSTEM_MESSAGE
    )