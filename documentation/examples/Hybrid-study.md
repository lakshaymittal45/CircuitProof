# Hybrid microgrid study

This example uses a synthetic 2 MW industrial load at 0.85 lagging power factor, 40% critical demand, an 11 kV supply with 250 MVA fault level and 415 V distribution. It uses two 3,150 kVA Dyn11 transformers with 6% impedance. The diesel generator remains on standby.

To reproduce the resource mix, save these values in Requirements and generate **Hybrid microgrid**. Select that candidate, open **Single-line & 3D**, choose **3D** and press **Run day**.

| Input | Setting |
| --- | --- |
| Requested PV capacity | 700 kWp |
| PV modules | 1,273 × 550 W, rounded up to 700.15 kWp |
| Wind turbine | 480 kW |
| Pumped storage | 400 kW, 800 kWh, 100 m head, 80% initial charge |
| Day controls | 1,000 W/m² peak sun, 8 m/s mean wind, 100% peak demand |

## Results

The [hourly CSV](Hybrid-day.csv) records 24 balanced AC operating points. The modeled loads consume 37,500 kWh. PV supplies 5,149.5 kWh and wind supplies 3,752.8 kWh. The grid supplies 28,743.8 kWh. Network losses total 611.2 kWh. Storage delivers 465.1 kWh net, drawing down initial reserves. Repeating the day would require a new initial charge or additional pumping.

At 17:00 the system draws 1,501.13 kW from the grid while pumped storage supplies 400 kW. At the end of that hour the upper reservoir holds an estimated 1,295 m³ of usable water. Click the storage model to inspect its [dispatch curve](Hydro-dispatch.svg), charge, energy and water volume.

![Hybrid equipment at 17:00](Hybrid-3D.png)

![Component and system traces at 17:00](Hybrid-charts.png)

## Calculation basis

- The backend solves a separate balanced AC power flow at the midpoint of each hour. The hour label identifies the start of the interval. Demand multipliers are 0.50 overnight, 0.75 from 06:00, 0.90 from 09:00, 1.00 from 17:00 and 0.65 from 22:00.
- The daylight curve is sinusoidal from 06:00 to 18:00. PV uses a fixed 96% conversion and an inverter rating cap. The wind profile varies by ±30% around the mean. The assumed turbine curve rises with the cube of speed from 3 to 12 m/s, stays rated up to 25 m/s and shuts down at 25 m/s.
- Storage uses an AC power and stored energy equivalent. Charging is scheduled from 10:00 to 16:00 and discharge from 17:00 to 22:00. The controller limits each step by available energy and power, with a 10% discharge reserve. Grid charging is allowed. Positive storage kW denotes discharge. Each direction uses the square root of the assumed round-trip efficiency.
- Illustrative round-trip efficiencies are 90% for lithium-ion, 75% for flow batteries, 80% for pumped hydro and 85% for flywheels. The pumped model converts stored potential energy to volume using constant head, water density of 1,000 kg/m³ and gravity of 9.80665 m/s².
- Hourly playback excludes electromagnetic transients, actual weather, site shading, converter controls, hydraulic transients, equipment aging and self-discharge. The storage cost estimates exclude civil works. Use measured profiles, manufacturer curves and site data for detailed design. The 3D geometry is illustrative.
