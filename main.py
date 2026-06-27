"""
CLI para classificar NF-e / NFC-e de ZIPs.

Uso:
  python main.py --zip arquivo.zip --saida ./saida
  python main.py --dir ./zips --saida ./saida
  python main.py --zip arquivo.zip --saida ./saida --uf SP
"""
import argparse
import sys
from pathlib import Path

from processor.file_handler import process_directory, process_zip_to_folders


def main():
    parser = argparse.ArgumentParser(
        description="Classifica XMLs de NF-e / NFC-e em intraestadual e interestadual."
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--zip", metavar="ARQUIVO.zip", help="ZIP único para processar")
    group.add_argument("--dir", metavar="PASTA", help="Pasta com vários ZIPs para processar")

    parser.add_argument(
        "--saida", metavar="PASTA", default="./saida",
        help="Pasta de saída (padrão: ./saida)"
    )
    parser.add_argument(
        "--uf", default="PR",
        help="UF do emitente/estado base (padrão: PR)"
    )

    args = parser.parse_args()
    output_dir = Path(args.saida)
    output_dir.mkdir(parents=True, exist_ok=True)

    def log(msg: str):
        print(f"  {msg}")

    if args.zip:
        zip_path = Path(args.zip)
        if not zip_path.exists():
            print(f"Erro: arquivo '{zip_path}' não encontrado.")
            sys.exit(1)

        print(f"\nProcessando: {zip_path.name}")
        result = process_zip_to_folders(zip_path, output_dir / zip_path.stem, args.uf, log)

        print(f"\n{'─'*40}")
        print(f"  Total processado : {result.total}")
        print(f"  Intraestadual    : {result.intraestadual}")
        print(f"  Interestadual    : {result.interestadual}")
        print(f"  Indefinido       : {result.indefinido}")
        print(f"  Saída em         : {output_dir / zip_path.stem}")

    else:
        dir_path = Path(args.dir)
        if not dir_path.exists():
            print(f"Erro: pasta '{dir_path}' não encontrada.")
            sys.exit(1)

        results = process_directory(dir_path, output_dir, args.uf, log)

        if not results:
            print("Nenhum arquivo ZIP encontrado na pasta informada.")
            sys.exit(0)

        print(f"\n{'─'*40}")
        total_geral = intra_geral = inter_geral = indef_geral = 0
        for nome, r in results.items():
            print(f"\n{nome}")
            print(f"  Total: {r.total}  |  Intra: {r.intraestadual}  |  Inter: {r.interestadual}  |  Indef: {r.indefinido}")
            total_geral += r.total
            intra_geral += r.intraestadual
            inter_geral += r.interestadual
            indef_geral += r.indefinido

        print(f"\n{'═'*40}")
        print(f"  TOTAL GERAL      : {total_geral}")
        print(f"  Intraestadual    : {intra_geral}")
        print(f"  Interestadual    : {inter_geral}")
        print(f"  Indefinido       : {indef_geral}")
        print(f"  Saída em         : {output_dir}")


if __name__ == "__main__":
    main()
