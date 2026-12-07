# Mathematical Formulation & Worked 3-Bus Numerical Derivation

This document provides the rigorous mathematical formulation underlying **PSA Power Studio** (3-to-30 bus power flow, symmetrical-component short-circuit analysis, and N-1 contingency screening) along with a complete, step-by-step numerical derivation on the **3-Bus Research & ETAP Benchmark**.

---

## 1. Per-Unit System & Physical-to-ETAP Base Conversions

For a three-phase system with nominal system base power $S_{\text{base}}$ (in $\text{MVA}$) and bus line-to-line base voltage $V_{\text{base}, i}$ (in $\text{kV}$):

$$Z_{\text{base}, i} = \frac{V_{\text{base}, i}^2}{S_{\text{base}}} \; [\Omega], \qquad Y_{\text{base}, i} = \frac{1}{Z_{\text{base}, i}} \; [\text{S}], \qquad I_{\text{base}, i} = \frac{S_{\text{base}}}{\sqrt{3}\, V_{\text{base}, i}} \; [\text{kA}]$$

For our 3-bus benchmark ($S_{\text{base}} = 100\text{ MVA}$, $V_{\text{base}} = 138\text{ kV}$):

$$Z_{\text{base}} = \frac{138^2}{100} = 190.44\;\Omega, \qquad I_{\text{base}} = \frac{100}{\sqrt{3} \times 138} = 0.41837\;\text{kA} = 418.37\;\text{A}$$

Equipment nameplate impedances given on rating $(S_{\text{old}}, V_{\text{old}})$ convert to the common system base via:

$$Z_{\text{pu, new}} = Z_{\text{pu, old}} \left(\frac{S_{\text{base, new}}}{S_{\text{old}}}\right) \left(\frac{V_{\text{old}}}{V_{\text{base, new}}}\right)^2$$

---

## 2. Nodal Admittance Matrix ($Y_{\text{bus}}$) Construction

Each in-service branch from bus $i$ to bus $j$ with series impedance $z_s = R + jX$, total shunt charging $y_{\text{sh}} = j\frac{B_{\text{total}}}{2}$ per $\pi$-leg, and complex off-nominal tap $t = a e^{j\phi}$ on the $i$-side satisfies:

$$\begin{bmatrix} I_i \\ I_j \end{bmatrix} = \begin{bmatrix} \dfrac{y_s + y_{\text{sh}}}{|t|^2} & -\dfrac{y_s}{t^*} \\ -\dfrac{y_s}{t} & y_s + y_{\text{sh}} \end{bmatrix} \begin{bmatrix} V_i \\ V_j \end{bmatrix}, \qquad y_s = \frac{1}{R + jX}$$

Bus shunt conductances/susceptances add directly to the diagonal: $Y_{ii} \leftarrow Y_{ii} + \frac{G_{\text{sh}, i} + j B_{\text{sh}, i}}{S_{\text{base}}}$.

### Worked 3-Bus $Y_{\text{bus}}$ Calculation

With $t = 1 \angle 0^\circ$ on all three 138 kV transmission lines:

| Line | $R + jX$ (pu) | $y_s = 1/(R + jX)$ (pu) | $y_{\text{sh}} = j B_{\text{total}}/2$ (pu) | Physical $R + jX$ ($\Omega$) |
| :--- | :--- | :--- | :--- | :--- |
| $1\text{–}2$ | $0.02 + j0.06$ | $5.0000 - j15.0000$ | $+j0.030$ | $3.8088 + j11.4264\;\Omega$ |
| $1\text{–}3$ | $0.08 + j0.24$ | $1.2500 - j3.7500$ | $+j0.025$ | $15.2352 + j45.7056\;\Omega$ |
| $2\text{–}3$ | $0.06 + j0.18$ | $1.6667 - j5.0000$ | $+j0.020$ | $11.4264 + j34.2792\;\Omega$ |

Assembling the diagonal and off-diagonal entries:

- $Y_{11} = y_{12} + y_{13} + j(0.030 + 0.025) = 6.2500 - j18.6950\;\text{pu}$
- $Y_{22} = y_{12} + y_{23} + j(0.030 + 0.020) = 6.6667 - j19.9500\;\text{pu}$
- $Y_{33} = y_{13} + y_{23} + j(0.025 + 0.020) = 2.9167 - j8.7050\;\text{pu}$

$$Y_{\text{bus}} = \begin{bmatrix} 6.2500 - j18.6950 & -5.0000 + j15.0000 & -1.2500 + j3.7500 \\ -5.0000 + j15.0000 & 6.6667 - j19.9500 & -1.6667 + j5.0000 \\ -1.2500 + j3.7500 & -1.6667 + j5.0000 & 2.9167 - j8.7050 \end{bmatrix}$$

---

## 3. Nonlinear AC Power Flow Equations (Polar Form)

Writing $V_i = |V_i|e^{j\delta_i}$, $Y_{ik} = G_{ik} + jB_{ik}$, and $\theta_{ik} = \delta_i - \delta_k$:

$$S_i = V_i I_i^* = V_i \sum_{k=1}^{N} Y_{ik}^* V_k^* = P_i + jQ_i$$

Separating real and reactive parts yields the nonlinear power injection equations:

$$P_i(\delta, |V|) = \sum_{k=1}^{N} |V_i||V_k|\left(G_{ik}\cos\theta_{ik} + B_{ik}\sin\theta_{ik}\right)$$

$$Q_i(\delta, |V|) = \sum_{k=1}^{N} |V_i||V_k|\left(G_{ik}\sin\theta_{ik} - B_{ik}\cos\theta_{ik}\right)$$

For an $N$-bus system with 1 Slack bus, $N_{\text{PV}}$ voltage-controlled buses, and $N_{\text{PQ}}$ load buses, the unknown state vector $x$ has dimension $(N-1) + N_{\text{PQ}}$:

$$x = \begin{bmatrix} \delta_{\text{non-slack}} \\ |V|_{\text{PQ}} \end{bmatrix}$$

---

## 4. Polar Newton-Raphson Method & Analytical Jacobian

At iteration $k$, the power mismatch vector is:

$$\Delta S^{(k)} = \begin{bmatrix} \Delta P^{(k)} \\ \Delta Q^{(k)} \end{bmatrix} = \begin{bmatrix} P_{\text{spec}} - P_{\text{calc}}(\delta^{(k)}, |V|^{(k)}) \\ Q_{\text{spec}} - Q_{\text{calc}}(\delta^{(k)}, |V|^{(k)}) \end{bmatrix}$$

First-order Taylor expansion yields the Newton-Raphson update $J^{(k)}\,\Delta x^{(k)} = \Delta S^{(k)}$, where:

$$J = \begin{bmatrix} J_1 & J_2 \\ J_3 & J_4 \end{bmatrix} = \begin{bmatrix} \dfrac{\partial P}{\partial \delta} & \dfrac{\partial P}{\partial |V|} \\[8pt] \dfrac{\partial Q}{\partial \delta} & \dfrac{\partial Q}{\partial |V|} \end{bmatrix}$$

With exact analytical partial derivatives:

- **Block $J_1$ ($\partial P_i / \partial \delta_m$)**:
  - Off-diagonal ($m \neq i$): $|V_i||V_m|(G_{im}\sin\theta_{im} - B_{im}\cos\theta_{im})$
  - Diagonal ($m = i$): $-Q_i - B_{ii}|V_i|^2$
- **Block $J_2$ ($\partial P_i / \partial |V_m|$)**:
  - Off-diagonal ($m \neq i$): $|V_i|(G_{im}\cos\theta_{im} + B_{im}\sin\theta_{im})$
  - Diagonal ($m = i$): $\dfrac{P_i}{|V_i|} + G_{ii}|V_i|$
- **Block $J_3$ ($\partial Q_i / \partial \delta_m$)**:
  - Off-diagonal ($m \neq i$): $-|V_i||V_m|(G_{im}\cos\theta_{im} + B_{im}\sin\theta_{im})$
  - Diagonal ($m = i$): $P_i - G_{ii}|V_i|^2$
- **Block $J_4$ ($\partial Q_i / \partial |V_m|$)**:
  - Off-diagonal ($m \neq i$): $|V_i|(G_{im}\sin\theta_{im} - B_{im}\cos\theta_{im})$
  - Diagonal ($m = i$): $\dfrac{Q_i}{|V_i|} - B_{ii}|V_i|$

---

## 5. Worked 3-Bus Numerical Solution (Verified)

**Bus Specifications ($100\text{ MVA}$ base):**
- Bus 1 (Slack): $|V_1| = 1.05\text{ pu},\ \delta_1 = 0^\circ$
- Bus 2 (PV): $|V_2| = 1.04\text{ pu},\ P_{\text{spec},2} = +0.60\text{ pu}$
- Bus 3 (PQ): $P_{\text{spec},3} = -1.00\text{ pu},\ Q_{\text{spec},3} = -0.35\text{ pu}$

**Initial Flat-Angle Estimate ($k=0$):** $\delta_2^{(0)} = 0,\ \delta_3^{(0)} = 0,\ |V_3|^{(0)} = 1.00\text{ pu}$.

1. **Calculated Powers at $k=0$** ($\cos 0 = 1,\ \sin 0 = 0 \implies P_i = |V_i|\sum_k |V_k|G_{ik},\ Q_i = -|V_i|\sum_k |V_k|B_{ik}$):
   - $P_2^{(0)} = 1.04\,[1.05(-5.0) + 1.04(6.6667) + 1.00(-1.6667)] = +0.017333\text{ pu}$
   - $P_3^{(0)} = 1.00\,[1.05(-1.25) + 1.04(-1.6667) + 1.00(2.9167)] = -0.129167\text{ pu}$
   - $Q_3^{(0)} = -1.00\,[1.05(3.75) + 1.04(5.00) + 1.00(-8.7050)] = -0.432500\text{ pu}$

2. **Initial Mismatch Vector $\Delta S^{(0)}$:**
   $$\Delta S^{(0)} = \begin{bmatrix} 0.600000 - 0.017333 \\ -1.000000 - (-0.129167) \\ -0.350000 - (-0.432500) \end{bmatrix} = \begin{bmatrix} +0.582667 \\ -0.870833 \\ +0.082500 \end{bmatrix}\;\text{pu}$$

3. **Analytical Jacobian $J^{(0)}$:**
   $$J^{(0)} = \begin{bmatrix} \frac{\partial P_2}{\partial \delta_2} & \frac{\partial P_2}{\partial \delta_3} & \frac{\partial P_2}{\partial |V_3|} \\[6pt] \frac{\partial P_3}{\partial \delta_2} & \frac{\partial P_3}{\partial \delta_3} & \frac{\partial P_3}{\partial |V_3|} \\[6pt] \frac{\partial Q_3}{\partial \delta_2} & \frac{\partial Q_3}{\partial \delta_3} & \frac{\partial Q_3}{\partial |V_3|} \end{bmatrix} = \begin{bmatrix} +21.580000 & -5.200000 & -1.733333 \\ -5.200000 & +9.137500 & +2.787500 \\ +1.733333 & -3.045833 & +8.272500 \end{bmatrix}$$

4. **Iteration 0 Linear Solve ($\Delta x^{(0)} = (J^{(0)})^{-1}\Delta S^{(0)}$):**
   $$\Delta x^{(0)} = \begin{bmatrix} \Delta\delta_2 \\ \Delta\delta_3 \\ \Delta|V_3| \end{bmatrix} = \begin{bmatrix} +0.004499\text{ rad} \\ -0.085855\text{ rad} \\ -0.022580\text{ pu} \end{bmatrix} \implies \begin{cases} \delta_2^{(1)} = +0.2578^\circ \\ \delta_3^{(1)} = -4.9191^\circ \\ |V_3|^{(1)} = 0.977420\text{ pu} \end{cases}$$

5. **Quadratic Convergence Trace ($\text{tol} = 10^{-10}\text{ pu}$):**
   - Iteration 0: $\max|\Delta S| = 8.708 \times 10^{-1}\text{ pu}$
   - Iteration 1: $\max|\Delta S| = 3.292 \times 10^{-2}\text{ pu}$
   - Iteration 2: $\max|\Delta S| = 2.155 \times 10^{-4}\text{ pu}$
   - Iteration 3: $\max|\Delta S| = 9.524 \times 10^{-9}\text{ pu}$
   - Iteration 4: $\max|\Delta S| = 7.216 \times 10^{-16}\text{ pu}$ (**Converged!**)

6. **Final Converged State & Branch Losses:**
   - Bus 1 (Slack): $1.050000\angle 0.0000^\circ\text{ pu},\quad S_{G1} = 44.0361 + j32.5080\text{ MVA}$
   - Bus 2 (PV): $1.040000\angle +0.2084^\circ\text{ pu},\quad S_{G2} = 60.0000 - j1.1243\text{ MVA}$
   - Bus 3 (PQ): $0.972159\angle -5.0986^\circ\text{ pu}\ (134.1579\text{ kV}),\quad S_{L3} = 100.0000 + j35.0000\text{ MVA}$
   - Total Active Loss: $P_{\text{loss}} = 4.03612\text{ MW}$ ($44.0361 + 60.0000 - 100.0000 = 4.0361\text{ MW}$ exact balance).

---

## 6. Fast Decoupled, Gauss-Seidel & DC Power Flow

- **Gauss-Seidel**: $V_i^{(k+1)} = V_i^{(k)} + \alpha \left[\frac{1}{Y_{ii}}\left(\frac{P_i - jQ_i}{(V_i^{(k)})^*} - \sum_{m \neq i} Y_{im}V_m\right) - V_i^{(k)}\right]$ ($\alpha = 1.4$). Converges linearly on the 3-bus system in **24 iterations**.
- **Fast Decoupled (XB)**: Decouples $P\text{–}\delta$ and $Q\text{–}|V|$ via constant $B'$ and $B''$ matrices: $B' \Delta\delta = \Delta P / |V|$, $B'' \Delta|V| = \Delta Q / |V|$. Converges in **7 iterations**.
- **DC Power Flow**: Assumes $|V_i| \approx 1.0\text{ pu}$, $R \ll X$, and $\sin(\delta_i - \delta_k) \approx \delta_i - \delta_k$, reducing the network to $P = B_{\text{dc}} \delta$. Useful for fast screening across $3\text{–}30$ bus networks.

---

## 7. Symmetrical Components & $Z_{\text{bus}}$ Short-Circuit Formulation

Using Fortescue's operator $a = e^{j120^\circ} = -\frac{1}{2} + j\frac{\sqrt{3}}{2}$ and transformation matrix:

$$A = \begin{bmatrix} 1 & 1 & 1 \\ 1 & a^2 & a \\ 1 & a & a^2 \end{bmatrix}, \qquad I_{abc} = A\, I_{012}, \qquad V_{abc} = A\, V_{012}$$

Given sequence admittance matrices $Y_{\text{bus}}^{(1)}, Y_{\text{bus}}^{(2)}, Y_{\text{bus}}^{(0)}$ (including generator subtransient reactances and transformer winding zero-sequence isolation), the driving-point Thevenin impedances at faulted bus $k$ are $Z_1 = Z_{\text{bus}, kk}^{(1)}$, $Z_2 = Z_{\text{bus}, kk}^{(2)}$, $Z_0 = Z_{\text{bus}, kk}^{(0)}$. For pre-fault voltage $V_f$ and fault impedance $Z_f$:

1. **Three-Phase (3P):** $I_{a1} = \dfrac{V_f}{Z_1 + Z_f},\ I_{a2} = I_{a0} = 0$
2. **Single Line-to-Ground (SLG):** $I_{a0} = I_{a1} = I_{a2} = \dfrac{V_f}{Z_0 + Z_1 + Z_2 + 3Z_f},\ I_a = 3I_{a1}$
3. **Line-to-Line (LL):** $I_{a1} = -I_{a2} = \dfrac{V_f}{Z_1 + Z_2 + Z_f},\ I_{a0} = 0,\ I_b = -j\sqrt{3}\,I_{a1}$
4. **Double Line-to-Ground (DLG):** $I_{a1} = \dfrac{V_f}{Z_1 + \left[Z_2 \parallel (Z_0 + 3Z_f)\right]}$

On the 3-bus benchmark at Bus 3 ($Z_1 = 0.0352 + j0.1781\text{ pu}$, $Z_0 = 0.0874 + j0.3397\text{ pu}$, $I_{\text{base}} = 0.41837\text{ kA}$):
- **3P Fault:** $I_{\text{sc}} = 2.3043\text{ kA}\ (5.5079\text{ pu},\ 550.79\text{ MVA})$
- **SLG Fault:** $I_{\text{sc}} = 1.7589\text{ kA}\ (4.2042\text{ pu},\ 420.42\text{ MVA})$
- **LL Fault:** $I_{\text{sc}} = 1.9956\text{ kA}\ (4.7700\text{ pu},\ 477.00\text{ MVA})$
- **DLG Fault:** $I_{\text{sc}} = 2.1483\text{ kA}\ (5.1350\text{ pu},\ 513.50\text{ MVA})$
