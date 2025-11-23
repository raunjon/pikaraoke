#!/usr/bin/env python3
"""
Quick script to check what values are being read from config.ini
"""
import configparser

config = configparser.ConfigParser()
config.read("config.ini")

print("\n" + "="*60)
print("CONFIG.INI VALUES:")
print("="*60)

if config.has_section("USERPREFERENCES"):
    for key, value in config.items("USERPREFERENCES"):
        print(f"  {key:25} = {value:15} (type: {type(value).__name__})")
else:
    print("No USERPREFERENCES section found!")

print("="*60)

# Test the conversion logic from get_user_preference
print("\nCONVERTED VALUES (how Karaoke reads them):")
print("="*60)

def convert_preference(pref_str):
    """Simulate the conversion logic in get_user_preference"""
    if pref_str == "True":
        return True, "bool"
    elif pref_str == "False":
        return False, "bool"
    elif pref_str.isnumeric():
        return int(pref_str), "int"
    elif pref_str.replace(".", "", 1).isdigit():
        return float(pref_str), "float"
    else:
        return pref_str, "str"

if config.has_section("USERPREFERENCES"):
    for key, value in config.items("USERPREFERENCES"):
        converted, conv_type = convert_preference(value)
        print(f"  {key:25} = {converted:15} (type: {conv_type})")

print("="*60)
