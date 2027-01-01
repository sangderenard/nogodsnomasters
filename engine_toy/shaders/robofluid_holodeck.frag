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
 *       - what stands on the ground drawn on the floor behind its kerb, as the eye sees it
 *       - flat solid glowing abyss pixel sheen where LOS drops below y=0
 *       - micro-roller friction-slide belt glint aligned with uBeltVel
 *   mode 1 (WALL_WIDE_LENS):
 *     Devious ultra-wide (~136 deg barrel fisheye) camera centered behind
 *     the -z display wall, peering THROUGH the wall's translucent backlit
 *     backface LED matrix (backface alpha) with Schlick Fresnel mirror
 *     reflections sweeping across the glossy side walls.
 */

// Every screen and wall camera is one region of one picture, drawn together in one draw: what a region shows comes with it.
in vec2 vUV;
out vec4 fragColor;

flat in int vMode;            // 0 = INSIDE_EYE, 1 = WALL_WIDE_LENS, 2 = one screen's own picture
flat in vec3 vInto;               // mode 1: from the camera's wall into the room
flat in int vSurface;             // mode 2: 0 floor, 1 -x wall, 2 +x wall, 3 -z wall, 4 +z wall, 5 ceiling
flat in vec3 vCorner;       // mode 2: the picture's top left corner in the room
flat in vec3 vAcross;       // ... from its left edge to its right edge
flat in vec3 vDown;         // ... from its top edge to its bottom edge
flat in vec2 vResolution;
uniform vec3 uEyeRoom;            // Occupant eye in 4x4x3m room coords
uniform float uYaw;
uniform float uPitch;
uniform vec2 uBeltVel;            // Live friction-sliding belt velocity (m/s)
uniform float uRoomSize;          // 4.0 m
uniform float uRoomHeight;        // 3.0 m
uniform float uZMax;              // 1.35 m
uniform float uBackfaceAlpha;     // 0.22 default translucent rear LED matrix
uniform float uFresnelScale;      // 0.56 default side-wall Fresnel reflection
uniform float uCornerSeamGain;    // 1.0 default 90-deg bezel seam sheen
flat in vec4 vSkin;               // what the picture is worn with: how much of it is there, the core's glow in the middle and at the rim, the glass's own white
uniform float uShadowGain;        // 1.0 default occupant wall shadow strength

// Live LLVM-evaluated 48x48 Robofluid Bezier floor textures:
//   R = height S(x, z), G = area_stretch sqrt(det g), B = 0, A = 1 where something solid stands
uniform sampler2D uFloorStateTex;

vec4 sampleFloor(vec2 xz) {
    vec2 uv = clamp((xz / uRoomSize) + 0.5, 0.0, 1.0);
    return texture(uFloorStateTex, uv);
}

// A screen is lit by the core behind it, and by the room's light that the milky glass sends back: with the lamps dead a ghost of
// the picture is left, and with the screen dead the bare core.
vec3 worn(vec3 picture) {
    const vec3 GLASS = vec3(0.93, 0.97, 1.0);
    vec2 out_of = (vUV * 2.0 - 1.0) * (vUV * 2.0 - 1.0);
    float glow = vSkin.y + (vSkin.z - vSkin.y) * (out_of.x + out_of.y);
    return clamp((glow + vSkin.w) * mix(GLASS, picture, vSkin.x), 0.0, 1.0);
}

// The world around the occupant's eye (robofluid_holodeck_world.vert/.frag draw it), by direction from that eye.
uniform samplerCube uWorld;
vec3 shadeLosWorld(vec3 rd) { return texture(uWorld, rd).rgb; }

// The ground the room stands over, seen straight down. The floor is real bent ground: it wears this, fixed to itself.
uniform sampler2D uGround;

// A picture that plays on the walls, over the world: once round them, from the corner at +x -z to the right as seen from inside.
uniform sampler2D uSheet;
vec4 sheet(vec3 at, int surfId) {
    float h = 0.5 * uRoomSize;
    float along = surfId == 2 ? at.z + h : surfId == 4 ? uRoomSize + h - at.x : surfId == 1 ? 2.0 * uRoomSize + h - at.z : 3.0 * uRoomSize + h + at.x;
    return surfId >= 1 && surfId <= 4 ? texture(uSheet, vec2(along / (4.0 * uRoomSize), 1.0 - at.y / uRoomHeight)) : vec4(0.0);
}

// What a screen shows at a place on it. Behind the foot of a wall the floor is a screen like the others.
vec3 shown(vec3 at, int surfId) {
    vec3 through = shadeLosWorld(normalize(at - uEyeRoom));
    vec4 over = sheet(at, surfId);
    return surfId != 0 ? mix(through, over.rgb, over.a) : mix(texture(uGround, at.xz / uRoomSize + 0.5).rgb, through, smoothstep(0.3, 0.6, sampleFloor(at.xz).a));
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

// The occupant as the wall camera sees them: a head and a torso standing on the floor.
bool hitOccupant(vec3 ro, vec3 rd, inout float t, out vec3 n) {
    bool hit = false;
    vec3 oc = ro - uEyeRoom;
    float b = dot(rd, oc), d = b * b - dot(oc, oc) + 0.145 * 0.145;
    if (d > 0.0) {
        float at = -b - sqrt(d);
        if (at > 0.02 && at < t) { t = at; hit = true; n = normalize(ro + rd * at - uEyeRoom); }
    }
    float a = dot(rd.xz, rd.xz), e = 2.0 * dot(rd.xz, oc.xz), f = dot(oc.xz, oc.xz) - 0.18 * 0.18, g = e * e - 4.0 * a * f;
    if (g > 0.0 && a > 1e-8) {
        float at = (-e - sqrt(g)) / (2.0 * a), y = ro.y + rd.y * at;
        if (at > 0.02 && at < t && y >= sampleFloor(uEyeRoom.xz).r && y <= uEyeRoom.y - 0.13) {
            t = at; hit = true; vec3 p = ro + rd * at; n = normalize(vec3(p.x - uEyeRoom.x, 0.0, p.z - uEyeRoom.z));
        }
    }
    return hit;
}

void main() {
    float halfS = 0.5 * uRoomSize;
    float aspect = vResolution.x / max(vResolution.y, 1.0);
    vec2 ndc = vUV * 2.0 - 1.0;

    if (vMode != 1) {
        // MODE 0: INSIDE-HOLODECK FIRST-PERSON VIEW; MODE 2: the same light, for each point of one screen
        float cp = cos(uPitch), sp = sin(uPitch);
        float cy = cos(uYaw), sy = sin(uYaw);
        vec3 fwd = vec3(cy * cp, sp, sy * cp);
        vec3 right = vec3(-sy, 0.0, cy);
        vec3 up = cross(right, fwd);
        float tanHalf = tan(radians(33.0));
        vec3 rd = normalize(fwd + ndc.x * aspect * tanHalf * right + ndc.y * tanHalf * up);

        vec3 hitRoom, hitNorm;
        int surfId;
        if (vMode == 2) {
            surfId = vSurface;
            hitRoom = vCorner + vAcross * vUV.x + vDown * (1.0 - vUV.y);
            if (surfId == 0) hitRoom.y = sampleFloor(hitRoom.xz).r;
        } else {
            intersectHolodeck(uEyeRoom, rd, hitRoom, hitNorm, surfId);
        }

        vec4 fl = sampleFloor(hitRoom.xz);
        vec3 rgb = shown(hitRoom, surfId);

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

        // Floor metric stretch sheen + treadmill belt micro-glint
        if (surfId == 0) {
            float stretchEx = clamp(fl.g - 1.06, 0.0, 0.9);
            rgb *= 1.0 + 0.42 * stretchEx * vec3(0.82, 0.95, 1.05);      // as strong as what it lies on is bright, or a dark place's walls stand on pale ones
            float bSpd = length(uBeltVel);
            if (bSpd > 0.05) {
                vec2 bDir = uBeltVel / bSpd;
                float perp = -bDir.y * hitRoom.x + bDir.x * hitRoom.z;
                float lines = pow(0.5 + 0.5 * sin(perp * 42.0), 6.0);
                rgb += 0.07 * min(1.0, bSpd) * lines * vec3(0.65, 0.80, 0.90);
            }
        }
        rgb = clamp(rgb * 0.96 + vec3(0.018, 0.024, 0.030), 0.0, 1.0);
        fragColor = vec4(worn(pow(rgb, vec3(1.0 / 1.15))), 1.0);
    } else {
        // MODE 1: DEVIOUS CENTER-WALL WIDE-LENS (BACKFACE ALPHA + FRESNEL REFLECTION)
        vec3 camPos = vec3(0.0, 1.48, 0.0) - vInto * (halfS + 0.14);
        vec3 fwd = normalize(vInto + vec3(0.0, -0.05, 0.0));
        vec3 right = normalize(cross(fwd, vec3(0.0, 1.0, 0.0)));
        vec3 up = cross(right, fwd);

        vec2 p = vec2(ndc.x * aspect, ndc.y);
        float rr = length(p);
        float rNorm = rr / sqrt(aspect * aspect + 1.0);
        float theta = radians(68.0) * (rNorm + 0.18 * pow(rNorm, 3.0));
        vec2 dir2 = (rr > 1e-6) ? (p / rr) * sin(theta) : vec2(0.0);
        vec3 rd = normalize(cos(theta) * fwd + dir2.x * right + dir2.y * up);

        // Pierce the translucent backface of the camera's own wall first
        float tBf = 0.14 / max(dot(rd, vInto), 1e-5);
        vec3 bfPt = camPos + rd * tBf;
        float bfAcross = dot(bfPt, right);
        bool hitsBf = (dot(rd, vInto) > 1e-5) && (abs(bfAcross) <= halfS) && (bfPt.y >= 0.0) && (bfPt.y <= uRoomHeight);
        vec3 roIn = hitsBf ? (bfPt + rd * 1e-3) : camPos;

        vec3 hitPt, hitNorm;
        int surfId;
        intersectHolodeck(roIn, rd, hitPt, hitNorm, surfId);

        vec3 interiorRgb = shown(hitPt, surfId);
        float cx = abs(abs(hitPt.x) - halfS), cz = abs(abs(hitPt.z) - halfS), ct = abs(hitPt.y - uRoomHeight);
        interiorRgb += clamp(exp(-max(cx, cz) / 0.04) + exp(-max(ct, min(cx, cz)) / 0.04), 0.0, 0.55) * vec3(0.12, 0.24, 0.30);
        float tBody = length(hitPt - roIn);
        vec3 bodyNorm;
        if (hitOccupant(roIn, rd, tBody, bodyNorm)) {
            interiorRgb = vec3(0.16, 0.13, 0.11) + pow(1.0 - abs(dot(bodyNorm, rd)), 2.0) * vec3(0.55, 0.68, 0.78);
        } else if (surfId == 0) {
            vec4 fl = sampleFloor(hitPt.xz);
            interiorRgb += clamp(fl.g - 1.08, 0.0, 0.8) * vec3(0.30, 0.55, 0.65);
        } else {
            // Schlick Fresnel grazing mirror reflection across glossy side walls
            float cosI = clamp(-dot(rd, hitNorm), 0.0, 1.0);
            float fresnel = 0.07 + uFresnelScale * pow(1.0 - cosI, 2.6);
            vec3 reflD = reflect(rd, hitNorm);
            vec3 refPt, refN;
            int refSurf;
            intersectHolodeck(hitPt + hitNorm * 1e-3, reflD, refPt, refN, refSurf);
            float tRef = length(refPt - hitPt);
            vec3 refBody;
            vec3 refRgb = hitOccupant(hitPt + hitNorm * 1e-3, reflD, tRef, refBody) ? vec3(0.85, 0.52, 0.24)
                        : shown(refPt, refSurf) * 0.92;
            refRgb *= vec3(0.88, 0.96, 1.05);
            interiorRgb = mix(interiorRgb, clamp(refRgb, 0.0, 1.0), fresnel);
        }

        vec3 finalRgb = vec3(0.025, 0.032, 0.044);
        if (hitsBf) {
            vec3 bfRgb = shadeLosWorld(normalize(bfPt - uEyeRoom));
            float scan = 0.5 + 0.5 * sin(bfAcross * 48.0) * sin(bfPt.y * 48.0);
            bool seamed = abs(fract(bfAcross + halfS) - 0.5) > 0.485 || abs(fract(bfPt.y) - 0.5) > 0.485;
            float bfA = clamp(uBackfaceAlpha + 0.11 * scan + (seamed ? 0.18 : 0.0), 0.0, 0.48);
            vec3 bfGhost = clamp(bfRgb * vec3(0.82, 0.96, 1.08) + vec3(0.03, 0.07, 0.09), 0.0, 1.0);
            finalRgb = mix(interiorRgb, bfGhost, bfA);
        }
        float vig = clamp(1.0 - 0.34 * pow(rNorm, 2.4), 0.52, 1.0);
        fragColor = vec4(worn(pow(clamp(finalRgb * vig, 0.0, 1.0), vec3(1.0 / 1.15))), 1.0);
    }
}
