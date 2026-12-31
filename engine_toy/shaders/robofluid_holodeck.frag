#version 430 core
/* Robofluid Holodeck 6-Screen Projection & Center-Wall Wide-Lens Shader.
 *
 * Preserves the exact off-axis 6-screen holodeck shader and uncanny tells:
 *   mode 0 (INSIDE_EYE):
 *     First-person raycast against the 4 display walls, ceiling, and live
 *     piecewise bicubic Bezier floor texture (uFloorHeight, uFloorStretch,
 *     uFloorLag, uFloorFov), projecting off-axis through the tracked eye
 *     into the LOS corridor world with:
 *       - 90-degree wall-corner, ceiling-edge, and rising floor-skirt sheen
 *       - occupant silhouette shadow cast onto the 2m "distant" wall
 *       - Riemannian metric sqrt(det g) texel stretch sheen on steep C0 creases
 *       - behind-the-back actuator slew-lag parallax distortion & shimmer
 *       - flat solid glowing abyss pixel sheen where LOS drops below y=0
 *       - micro-roller friction-slide belt glint aligned with uBeltVel
 *   mode 1 (WALL_WIDE_LENS):
 *     Devious ultra-wide (~136 deg barrel fisheye) camera centered behind
 *     the -z display wall, peering THROUGH the wall's translucent backlit
 *     backface LED matrix (backface alpha) with Schlick Fresnel mirror
 *     reflections sweeping across the glossy side walls.
 */

in vec2 vUV;
out vec4 fragColor;

uniform int uViewMode;            // 0 = INSIDE_EYE, 1 = WALL_WIDE_LENS
uniform vec2 uResolution;
uniform vec3 uEyeRoom;            // Occupant eye in 4x4x3m room coords
uniform float uYaw;
uniform float uPitch;
uniform vec2 uTerrainPhase;       // Continuous treadmill world offset (x, z)
uniform vec2 uBeltVel;            // Live friction-sliding belt velocity (m/s)
uniform float uRoomSize;          // 4.0 m
uniform float uRoomHeight;        // 3.0 m
uniform float uZMax;              // 1.35 m
uniform float uBackfaceAlpha;     // 0.22 default translucent rear LED matrix
uniform float uFresnelScale;      // 0.56 default side-wall Fresnel reflection
uniform float uCornerSeamGain;    // 1.0 default 90-deg bezel seam sheen
uniform float uShadowGain;        // 1.0 default occupant wall shadow strength

// Live LLVM-evaluated 48x48 Robofluid Bezier floor textures:
//   R = height S(x, z), G = area_stretch sqrt(det g), B = target_lag, A = fov_vis
uniform sampler2D uFloorStateTex;

vec4 sampleFloor(vec2 xz) {
    vec2 uv = clamp((xz / uRoomSize) + 0.5, 0.0, 1.0);
    return texture(uFloorStateTex, uv);
}

// Minimal procedural LOS brutalist corridor + abyss + jagged stairs evaluator
// (exact analytic twin of the prototype LOS mesh for standalone GPU preview).
vec3 shadeLosWorld(vec3 ro, vec3 rd) {
    float bestT = 1e6;
    vec3 hitP = ro;
    vec3 hitN = vec3(0.0, 1.0, 0.0);
    vec3 baseCol = vec3(0.06, 0.08, 0.10);
    float emissive = 0.0;

    // Corridor planes: z = +-4.6, x = -3.8 / +12.6, y = 4.6 ceiling, y = 0.18 floor
    float ts[6];
    ts[0] = (abs(rd.z) > 1e-6) ? (-4.6 - ro.z) / rd.z : -1.0;
    ts[1] = (abs(rd.z) > 1e-6) ? ( 4.6 - ro.z) / rd.z : -1.0;
    ts[2] = (abs(rd.x) > 1e-6) ? (12.6 - ro.x) / rd.x : -1.0;
    ts[3] = (abs(rd.x) > 1e-6) ? (-3.8 - ro.x) / rd.x : -1.0;
    ts[4] = (abs(rd.y) > 1e-6) ? ( 4.6 - ro.y) / rd.y : -1.0;
    ts[5] = (abs(rd.y) > 1e-6) ? ( 0.14 - ro.y) / rd.y : -1.0;

    vec3 norms[6] = vec3[6](
        vec3(0.0, 0.0,  1.0), vec3(0.0, 0.0, -1.0),
        vec3(-1.0, 0.0, 0.0), vec3(1.0, 0.0,  0.0),
        vec3(0.0, -1.0, 0.0), vec3(0.0, 1.0,  0.0)
    );
    vec3 cols[6] = vec3[6](
        vec3(0.28, 0.30, 0.33), vec3(0.26, 0.28, 0.31),
        vec3(0.22, 0.24, 0.26), vec3(0.20, 0.22, 0.25),
        vec3(0.16, 0.18, 0.21), vec3(0.36, 0.38, 0.39)
    );

    for (int i = 0; i < 6; ++i) {
        if (ts[i] > 1e-3 && ts[i] < bestT) {
            vec3 p = ro + rd * ts[i];
            if (i == 5 && p.x >= 1.2 && p.x <= 4.2 && p.z >= 0.55 && p.z <= 2.35) {
                continue; // Drop through into glowing subterranean pit abyss!
            }
            bestT = ts[i];
            hitP = p;
            hitN = norms[i];
            baseCol = cols[i];
            emissive = 0.0;
            if (i == 2 && abs(p.z) < 1.05 && p.y < 3.1) {
                baseCol = vec3(0.92, 0.76, 0.50); emissive = 1.0; // Far amber doorway
            } else if (i == 3 && abs(p.z) < 1.4 && p.y > 1.6 && p.y < 2.25) {
                baseCol = vec3(0.36, 0.74, 0.88); emissive = 1.0; // Rear cyan security slit
            } else if (i == 4 && abs(p.z) < 1.8 && abs(fract((p.x + 1.5) / 3.0) - 0.5) < 0.06) {
                baseCol = vec3(0.95, 0.92, 0.80); emissive = 1.0; // Overhead strip lights
            }
        }
    }

    // Deep glowing pit abyss floor (y = -3.6) if ray fell into shaft
    if (abs(rd.y) > 1e-6) {
        float tAbyss = (-3.6 - ro.y) / rd.y;
        if (tAbyss > 1e-3 && tAbyss < bestT) {
            vec3 p = ro + rd * tAbyss;
            bestT = tAbyss;
            hitP = p;
            hitN = vec3(0.0, 1.0, 0.0);
            float ring = step(0.82, max(abs((p.x - 2.7) / 1.5), abs((p.z - 1.45) / 0.9)));
            baseCol = mix(vec3(0.08, 0.24, 0.28), vec3(0.14, 0.72, 0.78), ring);
            emissive = ring * 0.85;
        }
    }

    vec3 lightDir = normalize(vec3(0.28, 0.88, -0.38));
    float ndotl = clamp(dot(hitN, lightDir), 0.0, 1.0);
    float grain = 0.055 * sin(hitP.x * 6.5) * sin(hitP.z * 6.5)
                + 0.035 * sin((hitP.x + hitP.y) * 11.0);
    vec3 shaded = mix(baseCol * (0.30 + 0.72 * ndotl + grain), baseCol * 1.15, emissive);
    float fog = clamp(1.0 - exp(-bestT * 0.065), 0.0, 0.78);
    return clamp(mix(shaded, vec3(0.06, 0.08, 0.10), fog), 0.0, 1.0);
}

// Intersect ray with 4 walls, ceiling, and deformed Bezier floor heightfield.
void intersectHolodeck(vec3 ro, vec3 rd, out vec3 hitPos, out vec3 hitNorm, out int surfId) {
    float halfS = 0.5 * uRoomSize;
    float bestT = 1e6;
    surfId = 5;
    hitNorm = vec3(0.0, -1.0, 0.0);

    float tx0 = (abs(rd.x) > 1e-6) ? (-halfS - ro.x) / rd.x : 1e6;
    float tx1 = (abs(rd.x) > 1e-6) ? ( halfS - ro.x) / rd.x : 1e6;
    float tz0 = (abs(rd.z) > 1e-6) ? (-halfS - ro.z) / rd.z : 1e6;
    float tz1 = (abs(rd.z) > 1e-6) ? ( halfS - ro.z) / rd.z : 1e6;
    float ty1 = (abs(rd.y) > 1e-6) ? (uRoomHeight - ro.y) / rd.y : 1e6;
    float ty0 = (abs(rd.y) > 1e-6) ? (0.0 - ro.y) / rd.y : 1e6;

    if (tx0 > 1e-4 && tx0 < bestT) { bestT = tx0; surfId = 1; hitNorm = vec3( 1.0, 0.0, 0.0); }
    if (tx1 > 1e-4 && tx1 < bestT) { bestT = tx1; surfId = 2; hitNorm = vec3(-1.0, 0.0, 0.0); }
    if (tz0 > 1e-4 && tz0 < bestT) { bestT = tz0; surfId = 3; hitNorm = vec3( 0.0, 0.0, 1.0); }
    if (tz1 > 1e-4 && tz1 < bestT) { bestT = tz1; surfId = 4; hitNorm = vec3( 0.0, 0.0,-1.0); }
    if (ty1 > 1e-4 && ty1 < bestT) { bestT = ty1; surfId = 5; hitNorm = vec3( 0.0,-1.0, 0.0); }
    if (ty0 > 1e-4 && ty0 < bestT) { bestT = ty0; surfId = 0; hitNorm = vec3( 0.0, 1.0, 0.0); }

    // Raymarch + 5-step bisection against live LLVM piecewise Bezier floor S(x, z)
    float prevT = 0.0;
    for (int i = 1; i <= 40; ++i) {
        float t = bestT * (float(i) / 40.0);
        vec3 p = ro + rd * t;
        if (abs(p.x) <= halfS && abs(p.z) <= halfS && p.y <= sampleFloor(p.xz).r) {
            float lo = prevT;
            float hi = t;
            for (int b = 0; b < 5; ++b) {
                float mid = 0.5 * (lo + hi);
                vec3 mp = ro + rd * mid;
                if (mp.y <= sampleFloor(mp.xz).r) hi = mid; else lo = mid;
            }
            bestT = 0.5 * (lo + hi);
            surfId = 0;
            hitNorm = vec3(0.0, 1.0, 0.0);
            break;
        }
        prevT = t;
    }
    hitPos = ro + rd * bestT;
}

void main() {
    float halfS = 0.5 * uRoomSize;
    float aspect = uResolution.x / max(uResolution.y, 1.0);
    vec2 ndc = vUV * 2.0 - 1.0;
    vec3 worldOff = vec3(uTerrainPhase.x, 0.02, uTerrainPhase.y);
    vec3 eyeWorld = uEyeRoom + worldOff;

    if (uViewMode == 0) {
        // MODE 0: INSIDE-HOLODECK FIRST-PERSON VIEW
        float cp = cos(uPitch), sp = sin(uPitch);
        float cy = cos(uYaw), sy = sin(uYaw);
        vec3 fwd = vec3(cy * cp, sp, sy * cp);
        vec3 right = vec3(-sy, 0.0, cy);
        vec3 up = cross(right, fwd);
        float tanHalf = tan(radians(33.0));
        vec3 rd = normalize(fwd + ndc.x * aspect * tanHalf * right + ndc.y * tanHalf * up);

        vec3 hitRoom, hitNorm;
        int surfId;
        intersectHolodeck(uEyeRoom, rd, hitRoom, hitNorm, surfId);

        vec4 fl = sampleFloor(hitRoom.xz);
        vec3 projRoom = hitRoom;
        if (surfId == 0) {
            projRoom.y += 0.65 * fl.b; // Actuator slew-lag parallax shear!
        }
        vec3 projDir = normalize(projRoom - uEyeRoom);
        vec3 rgb = shadeLosWorld(eyeWorld, projDir);

        // 90-degree corner, ceiling-edge & rising floor-skirt bezel sheen
        float ex = abs(abs(hitRoom.x) - halfS);
        float ez = abs(abs(hitRoom.z) - halfS);
        float et = abs(hitRoom.y - uRoomHeight);
        float wallCorner = exp(-max(ex, ez) / 0.032);
        float ceilSeam = exp(-max(et, min(ex, ez)) / 0.032);
        float skirtSeam = exp(-abs(hitRoom.y - fl.r) / 0.028) * exp(-min(ex, ez) / 0.05);
        float seam = clamp((0.30 * wallCorner + 0.24 * ceilSeam + 0.36 * skirtSeam) * uCornerSeamGain, 0.0, 0.55);
        rgb = mix(rgb, vec3(0.10, 0.16, 0.20), 0.35 * seam) + vec3(0.10, 0.16, 0.20) * (0.65 * seam);

        // Occupant physical silhouette shadow on the 2m "distant" walls
        vec3 torso = vec3(uEyeRoom.x, uEyeRoom.y - 0.55, uEyeRoom.z);
        vec3 bounce = vec3(uEyeRoom.x - 1.45 * cy, 2.75, uEyeRoom.z - 1.45 * sy);
        vec3 toHit = hitRoom - bounce;
        vec3 toTorso = torso - bounce;
        float tProj = dot(toHit, toTorso) / (dot(toTorso, toTorso) + 1e-6);
        vec3 closest = bounce + clamp(tProj, 0.0, 1.0) * toHit;
        float dxz = length(closest.xz - torso.xz);
        float dy = abs(closest.y - torso.y);
        if (tProj > 1.02 && dxz < 0.32 && dy < 0.78) {
            float sh = exp(-(pow(dxz / 0.26, 2.0) + pow(dy / 0.72, 2.0)));
            rgb *= (1.0 - ((surfId == 0 ? 0.22 : 0.30) * uShadowGain) * sh);
        }

        // Floor metric stretch sheen + slew-lag shimmer + treadmill belt micro-glint
        if (surfId == 0) {
            float stretchEx = clamp(fl.g - 1.06, 0.0, 0.9);
            rgb += 0.22 * stretchEx * vec3(0.75, 0.88, 0.96);
            rgb += clamp((abs(fl.b) - 0.06) * 2.2, 0.0, 0.45) * vec3(0.28, 0.72, 0.85);
            float bSpd = length(uBeltVel);
            if (bSpd > 0.05) {
                vec2 bDir = uBeltVel / bSpd;
                float perp = -bDir.y * hitRoom.x + bDir.x * hitRoom.z;
                float lines = pow(0.5 + 0.5 * sin(perp * 42.0), 6.0);
                rgb += 0.07 * min(1.0, bSpd) * lines * vec3(0.65, 0.80, 0.90);
            }
        }
        rgb = clamp(rgb * 0.96 + vec3(0.018, 0.024, 0.030), 0.0, 1.0);
        fragColor = vec4(pow(rgb, vec3(1.0 / 1.15)), 1.0);
    } else {
        // MODE 1: DEVIOUS CENTER-WALL WIDE-LENS (BACKFACE ALPHA + FRESNEL REFLECTION)
        vec3 camPos = vec3(0.0, 1.48, -halfS - 0.14);
        vec3 fwd = normalize(vec3(0.0, -0.05, 1.0));
        vec3 right = normalize(cross(fwd, vec3(0.0, 1.0, 0.0)));
        vec3 up = cross(right, fwd);

        vec2 p = vec2(ndc.x * aspect, ndc.y);
        float rr = length(p);
        float rNorm = rr / sqrt(aspect * aspect + 1.0);
        float theta = radians(68.0) * (rNorm + 0.18 * pow(rNorm, 3.0));
        vec2 dir2 = (rr > 1e-6) ? (p / rr) * sin(theta) : vec2(0.0);
        vec3 rd = normalize(cos(theta) * fwd + dir2.x * right + dir2.y * up);

        // Pierce the translucent -z wall backface first
        float tBf = (-halfS - camPos.z) / max(rd.z, 1e-5);
        vec3 bfPt = camPos + rd * tBf;
        bool hitsBf = (rd.z > 1e-5) && (abs(bfPt.x) <= halfS) && (bfPt.y >= 0.0) && (bfPt.y <= uRoomHeight);
        vec3 roIn = hitsBf ? (bfPt + rd * 1e-3) : camPos;

        vec3 hitPt, hitNorm;
        int surfId;
        intersectHolodeck(roIn, rd, hitPt, hitNorm, surfId);

        vec3 interiorRgb = shadeLosWorld(eyeWorld, normalize(hitPt - uEyeRoom));
        if (surfId == 0) {
            vec4 fl = sampleFloor(hitPt.xz);
            float retract = clamp((0.48 - fl.a) * 1.6, 0.0, 0.35);
            interiorRgb = mix(interiorRgb, vec3(0.28, 0.14, 0.38), retract)
                        + clamp(fl.g - 1.08, 0.0, 0.8) * vec3(0.30, 0.55, 0.65);
        } else {
            // Schlick Fresnel grazing mirror reflection across glossy side walls
            float cosI = clamp(-dot(rd, hitNorm), 0.0, 1.0);
            float fresnel = 0.07 + uFresnelScale * pow(1.0 - cosI, 2.6);
            vec3 reflD = reflect(rd, hitNorm);
            vec3 refPt, refN;
            int refSurf;
            intersectHolodeck(hitPt + hitNorm * 1e-3, reflD, refPt, refN, refSurf);
            vec3 refRgb = shadeLosWorld(eyeWorld, normalize(refPt - uEyeRoom)) * vec3(0.88, 0.96, 1.05);
            interiorRgb = mix(interiorRgb, clamp(refRgb, 0.0, 1.0), fresnel);
        }

        vec3 finalRgb = vec3(0.025, 0.032, 0.044);
        if (hitsBf) {
            vec3 bfRgb = shadeLosWorld(eyeWorld, normalize(bfPt - uEyeRoom));
            float scan = 0.5 + 0.5 * sin(bfPt.x * 48.0) * sin(bfPt.y * 48.0);
            float bfA = clamp(uBackfaceAlpha + 0.11 * scan, 0.0, 0.48);
            vec3 bfGhost = clamp(bfRgb * vec3(0.82, 0.96, 1.08) + vec3(0.03, 0.07, 0.09), 0.0, 1.0);
            finalRgb = mix(interiorRgb, bfGhost, bfA);
        }
        float vig = clamp(1.0 - 0.34 * pow(rNorm, 2.4), 0.52, 1.0);
        fragColor = vec4(pow(clamp(finalRgb * vig, 0.0, 1.0), vec3(1.0 / 1.15)), 1.0);
    }
}
