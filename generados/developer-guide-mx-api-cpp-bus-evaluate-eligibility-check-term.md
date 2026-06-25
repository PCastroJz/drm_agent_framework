# Guía de Implementación de Microservicio: `bus-evaluate-eligibility-check-term`

Como Senior Staff Engineer, he consolidado el Contrato de API aprobado y el Blueprint de Arquitectura de Referencia de Coppel para generar esta guía de implementación paso a paso. Sigue estas instrucciones rigurosamente para garantizar el cumplimiento de los estándares de la organización.

---

## 1. Microservice Overview

*   **Nombre del Microservicio**: `bus-evaluate-eligibility-check-term` (basado en `mx-api-cpp-bus-evaluate-eligibility-check-term`).
*   **Versión de Spring Boot**: `4.0.6` (según Blueprint).
*   **Patrón Arquitectónico**: Clean Architecture.
*   **Paquete Base**: `com.coppel`
*   **Context Path Base**: `/business/customer-management/v1/eligibility-check-term`
*   **Endpoint Expuesto**: `POST /evaluate`

---

## 2. Step-by-Step Implementation Flow

### Paso 1: Configuración (`application.yml` & `pom.xml`)

Modifica el archivo `src/main/resources/application.yml` para establecer el enrutamiento, el puerto y las dependencias externas (Feign).

```yaml
server:
  port: 8080
  servlet:
    context-path: /business/customer-management/v1/eligibility-check-term

spring:
  application:
    name: bus-evaluate-eligibility-check-term

# Configuración de clientes Feign para integraciones externas
services:
  ds-retrieve-credit-line-facility:
    url: ${DS_CREDIT_LINE_URL:http://localhost:8081}
  ds-retrieve-party-reference:
    url: ${DS_PARTY_REFERENCE_URL:http://localhost:8082}
  ps-evaluate-eligibility:
    url: ${PS_EVALUATE_ELIGIBILITY_URL:http://localhost:8083}

# Jasypt para encriptación de propiedades (Estándar Coppel)
jasypt:
  encryptor:
    password: ${JASYPT_PASSWORD}
```

### Paso 2: Request & Response DTOs

Crea las clases de mapeo en el paquete `com.coppel.dto`. Utilizaremos el wrapper estándar `Response<T>` del Blueprint que ya contiene el objeto `meta`.

**Request DTO (`com.coppel.dto.request.EvaluateEligibilityRequest`)**:
```java
package com.coppel.dto.request;

import com.fasterxml.jackson.annotation.JsonProperty;
import lombok.Data;
import java.math.BigDecimal;
import java.util.List;

@Data
public class EvaluateEligibilityRequest {
    private Area area;
    private Party party;
    private RetailStore retailStore;
    private List<Location> location;
    private List<Item> items;

    @Data
    public static class Area { private Integer areaID; }

    @Data
    public static class Party { private String partyID; }

    @Data
    public static class RetailStore { private Integer retailStoreID; }

    @Data
    public static class Location { private City city; }

    @Data
    public static class City { private String code; }

    @Data
    public static class Item {
        private String sku;
        @JsonProperty("merchandisehierarchytypecode")
        private String merchandiseHierarchyTypeCode;
        @JsonProperty("CurrentSaleUnitRetailPriceAmount")
        private BigDecimal currentSaleUnitRetailPriceAmount;
        private Integer cartLineItem;
        private Integer udi;
        private Integer term;
    }
}
```

**Response DTO (`com.coppel.dto.response.EligibilityCheckTermData`)**:
```java
package com.coppel.dto.response;

import lombok.Data;
import java.util.List;

@Data
public class EligibilityCheckTermData {
    private EligibilityCheckTerm eligibilityCheckTerm;

    @Data
    public static class EligibilityCheckTerm {
        private Integer quantityTerms;
        private List<Term> terms;
        private List<Term> estimatedTerms;
    }

    @Data
    public static class Term {
        private Integer term;
        private Integer code;
        private String name;
    }
}
```

### Paso 3: Controller Layer

Implementa el controlador en `com.coppel.controller`. El `TransactionInboundInterceptor` (del Blueprint) se encargará de inicializar el `MetaRS` y el `tracingId`.

```java
package com.coppel.controller;

import com.coppel.dto.request.EvaluateEligibilityRequest;
import com.coppel.dto.response.EligibilityCheckTermData;
import com.coppel.dto.response.Response; // Wrapper estándar del Blueprint
import com.coppel.service.EvaluateEligibilityService;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/evaluate")
public class EligibilityCheckTermController {

    private final EvaluateEligibilityService service;

    public EligibilityCheckTermController(EvaluateEligibilityService service) {
        this.service = service;
    }

    @PostMapping
    public ResponseEntity<Response<EligibilityCheckTermData>> evaluateEligibility(
            @RequestHeader("consumerRequestId") String consumerRequestId,
            @RequestHeader("token") String token,
            @RequestBody EvaluateEligibilityRequest request) {
        
        Response<EligibilityCheckTermData> response = service.evaluate(request, consumerRequestId, token);
        return ResponseEntity.ok(response);
    }
}
```

### Paso 4: Business Service Layer

Implementa la lógica de negocio en `com.coppel.service`. Aquí se orquestan las llamadas a los 3 microservicios definidos en el `api_flow` del contrato.

```java
package com.coppel.service.impl;

import com.coppel.client.CreditLineFacilityClient;
import com.coppel.client.PartyReferenceDataClient;
import com.coppel.client.EvaluateEligibilityProxyClient;
import com.coppel.dto.request.EvaluateEligibilityRequest;
import com.coppel.dto.response.EligibilityCheckTermData;
import com.coppel.dto.response.Response;
import com.coppel.service.EvaluateEligibilityService;
import com.coppel.util.MetaUtil; // Utilidad del Blueprint
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;

@Slf4j
@Service
@RequiredArgsConstructor
public class EvaluateEligibilityServiceImpl implements EvaluateEligibilityService {

    private final CreditLineFacilityClient creditLineClient;
    private final PartyReferenceDataClient partyReferenceClient;
    private final EvaluateEligibilityProxyClient eligibilityProxyClient;

    @Override
    public Response<EligibilityCheckTermData> evaluate(EvaluateEligibilityRequest request, String consumerRequestId, String token) {
        log.info("TB_0001: Iniciando transformación y evaluación para PartyID: {}", request.getParty().getPartyID());

        // 1. Llamada a DS-retrieve-credit-line-facility
        log.info("Llamando a Credit Line Facility...");
        Object creditLineResponse = creditLineClient.getCreditLine(request.getParty().getPartyID(), consumerRequestId, token);

        // 2. Llamada a DS-retrieve-party-reference-data-directory-entry
        log.info("TB_0002: Llamando a Party Reference Data...");
        Object partyResponse = partyReferenceClient.getPartyReference(request.getParty().getPartyID(), consumerRequestId, token);

        // 3. Llamada a PS-evaluate-eligibility-check-term
        log.info("TB_0003: Llamando a Evaluate Eligibility Proxy...");
        EligibilityCheckTermData proxyResponse = eligibilityProxyClient.evaluateTerms(request, consumerRequestId, token);

        // 4. TB_0004: Mapeo de datos de salida
        log.info("TB_0004: Mapeo de respuesta finalizado exitosamente.");
        
        Response<EligibilityCheckTermData> finalResponse = new Response<>();
        finalResponse.setMeta(MetaUtil.generateSuccessMeta(consumerRequestId));
        finalResponse.setData(proxyResponse);

        return finalResponse;
    }
}
```

### Paso 5: Client / External Integrations (Feign)

Crea las interfaces Feign en `com.coppel.client`. Asegúrate de propagar los headers requeridos.

```java
package com.coppel.client;

import com.coppel.dto.request.EvaluateEligibilityRequest;
import com.coppel.dto.response.EligibilityCheckTermData;
import org.springframework.cloud.openfeign.FeignClient;
import org.springframework.web.bind.annotation.*;

// 1. DS-retrieve-credit-line-facility
@FeignClient(name = "creditLineFacilityClient", url = "${services.ds-retrieve-credit-line-facility.url}")
public interface CreditLineFacilityClient {
    @GetMapping("/credit-line/{partyId}")
    Object getCreditLine(@PathVariable("partyId") String partyId, 
                         @RequestHeader("consumerRequestId") String consumerRequestId,
                         @RequestHeader("token") String token);
}

// 2. DS-retrieve-party-reference-data-directory-entry
@FeignClient(name = "partyReferenceDataClient", url = "${services.ds-retrieve-party-reference.url}")
public interface PartyReferenceDataClient {
    @GetMapping("/party-reference/{partyId}")
    Object getPartyReference(@PathVariable("partyId") String partyId, 
                             @RequestHeader("consumerRequestId") String consumerRequestId,
                             @RequestHeader("token") String token);
}

// 3. PS-evaluate-eligibility-check-term
@FeignClient(name = "evaluateEligibilityProxyClient", url = "${services.ps-evaluate-eligibility.url}")
public interface EvaluateEligibilityProxyClient {
    @PostMapping("/proxy/evaluate")
    EligibilityCheckTermData evaluateTerms(@RequestBody EvaluateEligibilityRequest request,
                                           @RequestHeader("consumerRequestId") String consumerRequestId,
                                           @RequestHeader("token") String token);
}
```

---

## 3. Standard Logging & Tracing Checklist

Para cumplir con el estándar de observabilidad de Coppel (Custom JSON logging y Datadog APM):

- [x] **MDC Tracing**: El `TransactionInboundInterceptor` (ubicado en `com.coppel.config`) debe capturar el header `consumerRequestId` y asignarlo al `MDC` bajo la clave `tracingId`.
- [x] **Propagación de Headers**: En las interfaces `@FeignClient`, el `consumerRequestId` debe inyectarse explícitamente (o mediante un `RequestInterceptor` global en `com.coppel.config`) para mantener la trazabilidad distribuida.
- [x] **Logging Interceptor**: Verifica que el `LoggingInterceptor` esté activo para truncar y ofuscar datos sensibles (PII/PCI) en los payloads de Feign antes de enviarlos a la consola/Datadog.
- [x] **Estructura JSON**: No uses `System.out.println`. Utiliza exclusivamente `log.info()`, `log.error()` de SLF4J/Lombok, los cuales son formateados por `CustomLoggingFormatter` a JSON.

---

## 4. Testing & Verification

Utiliza los siguientes comandos cURL para verificar los escenarios definidos en el contrato.

**Escenario 1: HTTP 200 (Success)**
```bash
curl -X POST http://localhost:8080/business/customer-management/v1/eligibility-check-term/evaluate \
-H "Content-Type: application/json" \
-H "consumerRequestId: 27d00424-85c2-45ba-b2b1-4a5f8e412201" \
-H "token: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..." \
-d '{
  "area": { "areaID": 1 },
  "party": { "partyID": "123123123123" },
  "retailStore": { "retailStoreID": 803 },
  "location": [ { "city": { "code": "24" } } ],
  "items": [
    {
      "sku": "22321312",
      "merchandisehierarchytypecode": "MOTO",
      "CurrentSaleUnitRetailPriceAmount": 234.56,
      "cartLineItem": 3,
      "udi": 1,
      "term": 12
    }
  ]
}'
```

**Escenario 2: HTTP 400 (Bad Request - Faltan Headers o Body Inválido)**
```bash
curl -X POST http://localhost:8080/business/customer-management/v1/eligibility-check-term/evaluate \
-H "Content-Type: application/json" \
-H "consumerRequestId: 27d00424-85c2-45ba-b2b1-4a5f8e412201" \
-d '{ "area": null }' 
# Retornará HTTP 400 gestionado por el GlobalExceptionHandler en com.coppel.exception
```

**Escenario 3: HTTP 401 (Unauthorized - Token Inválido)**
```bash
curl -X POST http://localhost:8080/business/customer-management/v1/eligibility-check-term/evaluate \
-H "Content-Type: application/json" \
-H "consumerRequestId: 27d00424-85c2-45ba-b2b1-4a5f8e412201" \
-H "token: INVALID_TOKEN" \
-d '{ "party": { "partyID": "123123123123" } }'
# Retornará HTTP 401 gestionado por el API Gateway o el Interceptor de Seguridad
```