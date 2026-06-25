# document_parser.py
import os
import xml.etree.ElementTree as ET

# Intentar importar librerías opcionales con Graceful Degradation
try:
    from docx import Document
except ImportError:
    Document = None

try:
    from pypdf import PdfReader
except ImportError:
    PdfReader = None


class DocumentParser:
    """Administrador de Archivos encargado de procesar y normalizar contratos a Markdown."""
    
    @staticmethod
    def parse_docx(file_path: str) -> str:
        if Document is None:
            raise ImportError("La librería 'python-docx' no está instalada. Ejecuta: pip install python-docx")
        
        doc = Document(file_path)
        markdown_lines = []
        for paragraph in doc.paragraphs:
            text = paragraph.text.strip()
            if not text:
                continue
            if paragraph.style.name.startswith('Heading'):
                level = paragraph.style.name[-1]
                markdown_lines.append(f"\n{'#' * int(level) if level.isdigit() else '##'} {text}\n")
            else:
                markdown_lines.append(text)
                
        for table in doc.tables:
            markdown_lines.append("\n")
            for i, row in enumerate(table.rows):
                row_data = [cell.text.replace("\n", " ").strip() for cell in row.cells]
                markdown_lines.append("| " + " | ".join(row_data) + " |")
                if i == 0:
                    markdown_lines.append("|" + "---| " * len(row_data))
            markdown_lines.append("\n")
            
        return "\n".join(markdown_lines)

    @staticmethod
    def parse_pdf(file_path: str) -> str:
        if PdfReader is None:
            raise ImportError("La librería 'pypdf' no está instalada. Ejecuta: pip install pypdf")
            
        reader = PdfReader(file_path)
        extracted_text = []
        for i, page in enumerate(reader.pages):
            text = page.extract_text()
            if text:
                extracted_text.append(f"\n## Página {i + 1}\n")
                extracted_text.append(text)
        return "\n".join(extracted_text)

    @staticmethod
    def parse_xml(file_path: str) -> str:
        try:
            tree = ET.parse(file_path)
            root = tree.getroot()
            xml_str = ET.tostring(root, encoding='utf-8').decode('utf-8')
            return f"```xml\n{xml_str}\n```"
        except Exception as e:
            raise ValueError(f"Error parseando el archivo XML: {str(e)}")

    @classmethod
    def convert_to_markdown(cls, file_path: str) -> str:
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"El archivo no se encuentra en la ruta: {file_path}")
            
        _, ext = os.path.splitext(file_path.lower())
        
        print(f"[Parser] Procesando archivo con extensión: {ext}")
        if ext == '.docx':
            return cls.parse_docx(file_path)
        elif ext == '.pdf':
            return cls.parse_pdf(file_path)
        elif ext in ['.xml', '.xsd']:
            return cls.parse_xml(file_path)
        elif ext in ['.md', '.txt']:
            with open(file_path, 'r', encoding='utf-8') as f:
                return f.read()
        else:
            raise ValueError(f"Formato de archivo '{ext}' no soportado.")
        
    @classmethod
    def scan_springboot_project(cls, root_dir: str) -> dict:
        """Escanea recursivamente un proyecto de Spring Boot y extrae archivos y estructura clave."""
        project_tree = []
        file_contents = {}
        
        target_extensions = ('.java', '.yml', '.yaml', '.properties', '.xml')
        exclude_dirs = {'.git', '.idea', 'target', '.venv', 'bin'}

        print(f"[Parser] Escaneando directorio del microservicio: {root_dir}")
        
        for root, dirs, files in os.walk(root_dir):
            dirs[:] = [d for d in dirs if d not in exclude_dirs]
            
            rel_path = os.path.relpath(root, root_dir)
            if rel_path == '.':
                rel_path = 'root'
                
            folder_info = {"folder": rel_path, "files": []}
            
            for file in files:
                folder_info["files"].append(file)
                full_path = os.path.join(root, file)
                _, ext = os.path.splitext(file.lower())
                
                # Búsqueda exhaustiva e insensible a mayúsculas/minúsculas de archivos críticos
                file_lower = file.lower()
                is_pom = file_lower == 'pom.xml'
                is_yml = file_lower in ['application.yml', 'application.yaml', 'application.properties']
                is_log_config = file_lower in ['logback-spring.xml', 'log4j2.xml']
                is_java_logic = ext == '.java' and any(keyword in file_lower for keyword in ['config', 'controller', 'service', 'filter', 'client', 'application', 'log'])
                
                if is_pom or is_yml or is_log_config or is_java_logic:
                    try:
                        with open(full_path, 'r', encoding='utf-8', errors='ignore') as f:
                            # Capturar suficiente contenido (hasta 15000 chars para el POM/YML si son grandes)
                            content = f.read(15000)
                            key_name = os.path.join(rel_path, file)
                            file_contents[key_name] = content
                    except Exception as e:
                        file_contents[os.path.join(rel_path, file)] = f"Error leyendo archivo: {e}"
            
            project_tree.append(folder_info)

        return {
            "project_structure": project_tree,
            "key_files_content": file_contents
        }