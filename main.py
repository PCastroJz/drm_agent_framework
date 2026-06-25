# main.py
import asyncio
import os
from tkinter import Tk, filedialog
from orchestrator import APIContractOrchestrator, JavaProjectOrchestrator

def select_target() -> tuple:
    """Abre un diálogo visual para que el usuario seleccione un archivo de contrato o una carpeta de código."""
    root = Tk()
    root.withdraw()
    root.attributes('-topmost', True)
    
    print("\n[Selección] Elige el tipo de entrada:")
    print("1. Analizar e interpretar un Contrato de Servicio (Archivo .docx, .pdf, .xml)")
    print("2. Analizar Código Fuente y Estructura de un Microservicio Spring Boot (Carpeta)")
    
    opcion = input("Introduce el número de tu opción (1 o 2): ").strip()
    
    if opcion == "1":
        file_path = filedialog.askopenfilename(
            title="Selecciona el contrato del servicio",
            filetypes=[("Contratos", "*.docx;*.pdf;*.xml;*.xsd;*.md;*.txt")]
        )
        return "FILE", file_path
    elif opcion == "2":
        dir_path = filedialog.askdirectory(
            title="Selecciona la carpeta raíz del Microservicio Spring Boot"
        )
        return "DIR", dir_path
    else:
        print("[Selección] Opción no válida.")
        return None, None

async def main():
    print("=" * 60)
    print("   COPPEL AGENT FRAMEWORK - ARCHITECT PLATFORM  ")
    print("=" * 60)
    
    mode, target_path = select_target()
    
    if not target_path:
        print("\n[Consola] Cancelado o entrada inválida.")
        return
        
    if mode == "FILE":
        print(f"[Consola] Ejecutando análisis de Contrato: {target_path}")
        orchestrator = APIContractOrchestrator()
        await orchestrator.run_flow_async(target_path)
    elif mode == "DIR":
        print(f"[Consola] Ejecutando análisis de Código Fuente: {target_path}")
        orchestrator = JavaProjectOrchestrator()
        await orchestrator.analyze_project_async(target_path)

if __name__ == "__main__":
    asyncio.run(main())