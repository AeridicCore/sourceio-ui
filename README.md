# SourceIO UI

Get a rigged Blender character into **Source Filmmaker** without writing a
QC file or wiring SourceIO's node graph by hand.

You press **Scan scene**, check a few lists, press **Build nodes**, then
**Compile**. The add-on sets everything up for
[SourceIO](https://github.com/REDxEYE/SourceIO), which writes the files SFM
needs: the model, its materials and textures, bodygroups, eyes and facial
flexes. No QC to write, no studiomdl command line to run.

Want to know exactly what each step does? See
[How it works](docs/how-it-works.md).

- [What you need](#what-you-need)
- [Install](#install)
- [The short version](#the-short-version)
- [The panels, one by one](#the-panels-one-by-one)
- [If Build says no](#if-build-says-no)
- [Not supported yet](#not-supported-yet)

## What you need

- **Blender 5.2** or newer.
- **SourceIO**, a recent version from its `master` branch (commit
  [`271303c`](https://github.com/REDxEYE/SourceIO/commit/271303ccd04dbdc58a6323d41e28ef42c4219b66)
  or newer), installed and turned on. If it's missing or too old, the
  **Build** panel tells you.
- A character with an **armature** (rig) that its meshes are attached to.

## Install

1. Make the add-on zip. In a terminal, in this folder, run:

   ```bash
   blender --command extension build --source-dir . --output-dir dist
   ```

2. In Blender: **Edit › Preferences › Get Extensions**, click the small
   **⌄** arrow at the top right, choose **Install from Disk…**, and pick the
   zip in the `dist` folder.
3. Open the 3D Viewport sidebar with **N**. The add-on lives in the
   **SFM Export** tab.

## The short version

1. **Model Setup**: pick your SFM `game\usermod` folder in **Game root**
   and type a **Model path**. Press **Scan scene**.
2. **Models**: check that each mesh has the right role.
3. **Materials**: if you see warning triangles, press **Bake all layered**.
4. **Eyes**: only if your character has separate eye meshes.
5. **Flexes**: check the number of sliders (see [Flexes](#flexes) if it says "Over 128").
6. **Build**: press **Build nodes**, then **Compile**.
7. Open SFM and load your model from the path you typed.

Changed something? Press **Scan scene** again (it keeps your choices), then
**Build nodes** and **Compile** again. Make your changes in these panels, not
in the node tree: **Build nodes** throws the old tree away.

## The panels, one by one

### Model Setup

Where the model goes and how it's compiled.

![Model Setup panel](docs/images/model_setup.png)

| Field / button | What it does |
|---|---|
| **Rig** | Your character's armature. **Scan scene** fills it in for you (it prefers one called `rig_deform`). |
| **Bone renames** | Optional. A list that renames bones for SFM (for example to `bip_` names). The refresh button fills it with all your bones; the folder button reads renames from a `.qci` file. |
| **Model path** | Where the model ends up in SFM, such as `models/mychar/mychar.mdl`. This is what you look for in SFM's model browser. |
| **Material folder** | Where the textures go. It follows **Model path** on its own; change it only if you want textures somewhere else. |
| **Game root** | Your SFM mod folder, usually `…\SourceFilmmaker\game\usermod\`. Picking it also fills in **Content root**. |
| **Content root** | Where the source files go before compiling, usually `…\SourceFilmmaker\content\usermod\`. Filled in for you (and created if it's missing). |
| **Scale** | Size conversion from Blender to SFM. Leave it at 39.37. |
| **Compiler** | Leave it on **Direct export**. It compiles the model straight from Blender, with no QC files, and it can go past studiomdl's 128-flex limit. The other choices use studiomdl. |
| **Create IK rig script** | Also makes an SFM rig script, so you can add IK to the model in SFM (right-click the animation set › *Rig* › `<model name>_rig`). |
| **Scan scene** | Finds every mesh and material of your character. Press it first, and again after you add or remove meshes. |

### Models

What each mesh becomes in SFM.

![Models panel](docs/images/models.png)

Every mesh has a **role**:

| Role | In SFM |
|---|---|
| **$model** | Always visible (body, head). |
| **$bodygroup** | Something you can switch on and off, like clothes or hair. |
| **Eye** | An eyeball that can look at things. |
| **Skip** | Not exported. |

**QC name** is the name the mesh gets in the files. You rarely need to touch it.

**Bodygroups** (inside Models) are the switches you see in SFM's bodygroup
list. Each one has one or more choices, such as *short hair* / *long hair*.

| Button | What it does |
|---|---|
| **+** / **−** | Make a new bodygroup from the meshes selected in the viewport / delete the selected bodygroup. |
| Arrows | Move the bodygroup up or down in SFM's list. |
| **Assign** | Put the meshes selected in the viewport into this bodygroup. |
| **Remove** | Take the selected meshes out of it. |
| **Select** / **Deselect** | Select this bodygroup's meshes in the viewport. |
| **Choices** list | The meshes in this bodygroup. The top one is what SFM shows first. |
| **Blank** | Adds an "off" choice, so the bodygroup can be switched off entirely. |

### Materials

How each material looks in SFM.

![Materials panel](docs/images/materials.png)

| Field / button | What it does |
|---|---|
| Shader (in the list) | **VertexLitGeneric** for almost everything. **UnlitGeneric** for things that should glow evenly. Eye shaders are set in the Eyes panel. |
| **Base texture** | The colour texture SFM uses. Found for you by **Scan scene**. |
| **Normal map** | The bumps texture. Found for you. |
| **Flip green** | Turn on if the bumps look inside-out in SFM. |
| ⚠ warning triangle | This material is made of several layered textures, which SFM can't read. Only the first texture would be used, so bake it. |
| **Bake textures** / **Bake again** | Bakes the selected material's layers into one texture. |
| **Bake all layered** | Bakes every material with a warning triangle in one go. |

Baking saves your .blend first, never changes your objects or materials, and
leaves no empty or black areas in the texture.

### Eyes

Only matters if your character has separate eye meshes set to **Eye** in
Models.

![Eyes panel](docs/images/eyes.png)

| Field / button | What it does |
|---|---|
| **Place eye position** | Adds a small marker so you can show where the eyes look from (usually the bridge of the nose). Move it, then press **Store eye position**. If you never do this, **Build nodes** puts it between the eyes for you. |
| **Shader** | **Eyes** is what most SFM models use. **EyeRefract** is the fancier, more realistic one. |
| **Eye range** | How far the eyes can turn in SFM. |
| **Pupil Angle** | Use it if the pupils look cross-eyed or wall-eyed when looking straight ahead. The line under it shows a good starting value. |
| **Iris angle** | Turns the irises slightly outward. Valve uses 2–4. |
| **Diameter** | Eyeball size, measured for you. |
| **Iris size** | How big the iris texture is on the eye. |
| **Advanced** › **Bone** | The bone the eyes move with, usually the head. |
| **Advanced** › **Iris texture** / **Bake from material** | The picture of the iris. If your eye is a procedural shader, **Bake from material** makes the picture for you. |

### Flexes

Facial expressions, made from your shape keys.

![Flexes panel](docs/images/flexes.png)

It shows how many sliders your model will have in SFM. **"Over 128"** is
studiomdl's limit:

- With **Direct export** (the default compiler), it doesn't matter: the model
  compiles and works in SFM. Only HLMV's preview can't show it.
- With any other compiler, studiomdl fails. Mute some shape keys (the
  checkbox next to each shape key in Blender) until it's 128 or fewer.

Shape keys named `Something.L` and `Something.R` become one left/right slider
in SFM. A key named `First_Second` (where both are shape keys) is a
corrective and gets no slider of its own.

### Procedural Bones

Optional, for helper bones that move on their own, like twist bones in the
forearms. Most characters don't need this. It starts closed.

![Procedural Bones panel](docs/images/procedural_bones.png)

| Button | What it does |
|---|---|
| **Live preview** | Shows in Blender how the helper bones will move in SFM while you pose the rig. |
| **Restore** | Turns the preview off and puts your bone constraints back. |
| **+** / **−** | Add or remove a helper bone. |
| ● (record) | Saves the current pose as a trigger for the selected helper. |
| ⤓ (import) | Loads helper bones from a `.vrd` file. |

### Build

Makes the model.

![Build panel](docs/images/build.png)

| Button | What it does |
|---|---|
| **Build nodes** | Sets everything up for SourceIO. Press it again after any change. |
| **Open node tree** | Shows what was built, if you're curious. You don't need to edit anything there. |
| **Preview** | Shows the compile script without writing any files. |
| **Export** | Writes the files without compiling. |
| **Compile** | Writes the files and compiles the model for SFM. This is the one you want. |

## If Build says no

Build changes nothing and tells you why. The usual reasons:

| Message is about… | Fix |
|---|---|
| No `$model` | Set at least one mesh (the body) to **$model** in Models. |
| New materials | Press **Scan scene** again. |
| Two meshes or materials with the same file name | Rename one of them in Blender. |
| Both eyes in one mesh | Split them: Edit Mode › **P** › *By Loose Parts*. |
| Both eyes use the same material | Give each eye its own material. |
| An eye with no iris texture | Eyes › Advanced › **Bake from material**, or pick a texture. |
| Bone renames | Fix the line it names in the **Bone renames** text. |

Over 128 flexes doesn't stop Build. With Direct export the model
works in SFM (not in HLMV); with the other compilers studiomdl fails. See
[Flexes](#flexes).

## Not supported yet

Eyelid flexes, jigglebones, extra attachments, hitboxes, skins and LODs. You
can add them with SourceIO's own nodes after building, but the next
**Build nodes** replaces them.

## For developers

Tests, the full rules and the design notes are in
[How it works](docs/how-it-works.md#development) and `docs/superpowers/`.

## License

MIT, like SourceIO.
