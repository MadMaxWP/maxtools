from tools.ip_range_calculator import tool

about = "Smallest range that has all the IPs"
params = {"ips": ("IPs with a comma or space between them", "192.0.2.1,192.0.2.200", True)}
reply = {"range": "192.0.2.0/24", "too_big": False}
run = tool.run
