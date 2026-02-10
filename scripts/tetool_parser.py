#!/usr/bin/env python3
import argparse
import os
import sys
from pathlib import Path

# Add src to python path to allow imports
sys.path.append(str(Path(__file__).parent.parent / "src"))

from tetool.core.data_parser import ND4Cap
from tetool.config.logging import setup_logger

def main():
    parser = argparse.ArgumentParser(description="TE-tool Data Parser CLI")
    parser.add_argument("--input", "-i", required=True, help="Path to input log file")
    parser.add_argument("--output", "-o", required=True, help="Path to output directory")
    parser.add_argument("--cover-enable", action="store_true", default=True, help="Enable cover mode (default: True)")
    parser.add_argument("--debug", action="store_true", help="Enable debug logging")

    args = parser.parse_args()

    # Setup logger
    log_level = "DEBUG" if args.debug else "INFO"
    logger = setup_logger(name="ParserCLI", log_file="parser.log", level=log_level)

    input_path = Path(args.input)
    output_dir = Path(args.output)

    if not input_path.exists():
        logger.error(f"Input file not found: {input_path}")
        sys.exit(1)

    if not output_dir.exists():
        logger.info(f"Output directory does not exist, creating: {output_dir}")
        output_dir.mkdir(parents=True, exist_ok=True)

    logger.info(f"Processing {input_path} -> {output_dir}")

    try:
        # ND4Cap expects strings for paths and filenames
        # It concatenates path_in + log_file internally, so we need to be careful.
        # ND4Cap(logger, cover_enable, path_in, path_out, log_file, csv_file)
        # self.log_file = self.path_in+'/'+log_file
        
        # To support absolute paths properly with ND4Cap's current logic (path_in + '/' + log_file),
        # we can pass the directory as path_in and the filename as log_file.
        
        path_in = str(input_path.parent)
        log_file = input_path.name
        
        csv_file = input_path.stem + ".csv"
        
        parser_instance = ND4Cap(
            logger=logger,
            cover_enable=args.cover_enable,
            path_in=path_in,
            path_out=str(output_dir),
            log_file=log_file,
            csv_file=csv_file
        )
        
        logger.info("Collecting data...")
        parser_instance.collectData()
        
        logger.info("Writing CSV...")
        parser_instance.write_csv()
        
        logger.info("Processing complete.")
        
    except Exception as e:
        logger.error(f"An error occurred: {e}", exc_info=True)
        sys.exit(1)

if __name__ == "__main__":
    main()
