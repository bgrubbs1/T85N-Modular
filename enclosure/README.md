# Taller T85N case

Single assembled enclosure with a lower diagnostic dock reserve, the existing UNO Q/T85L assembly and an upper 60 × 46 mm communications tray. The parametric geometry keeps the measured nominal enclosure plan of 93.70 × 88.30 mm, the existing PCB coordinate system and measured port apertures. The stock shell is 43.2 mm high. This concept extends the lower enclosure by 18 mm and the roof by 22 mm to give an 83.2 mm outer height.

The case contains separate printable lower shell, lid and small comms tray. Its lower bay and extra right-side window are clearance reservations for a mechanically supported passive dock; a real connector model and mating fixture are outstanding. The existing T85L connector is side-facing, so confirm the insertion path and required depth before final print. Motor-vehicle knee clearance and connector-load transfer remain open.

The geometry retains measured OBD, J5, microSD, USB-C and FD3 windows, adds a short keyed GNSS harness route and two antenna openings. It includes provisional mounting bosses in the existing board datum frame. The bosses and case fastener details require physical verification. Keep the top antenna area in nonmetallic material. Use an automotive-temperature-rated material with an appropriate print process after thermal evaluation. Case fit, strain relief, ingress, vibration and temperature remain unverified.

Run the local parametric program with CadQuery. Generated STL/STEP files are dimensioned mechanical fit-study outputs. The original 85 × 80 mm T85L PCB and official case remain the frozen references. No PCB layout changes are required by this geometry study.

```powershell
python enclosure/case.py
```
