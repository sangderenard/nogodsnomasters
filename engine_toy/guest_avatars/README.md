# Woodland guest bodies

Eight original miniatures draw on the species in Alton Langford’s Ranger Rick era. The field hat and fox scarf are documented motifs. The other gear and colors are new designs for this roster.

| Body | Wearable | Readable from the back |
| --- | --- | --- |
| Raccoon | Green field hat and brass pin | Banded tail |
| Red fox | Teal trail scarf | Cream-tipped brush |
| Badger | Ochre crossbody satchel | Low, broad body |
| River otter | Blue kerchief | Tapered swimming tail |
| Squirrel | Indigo pocket vest | Tall curled tail |
| Hare | Plum scarf | Long ears and white tail puff |
| Black bear | Rust canvas day pack | Round ears and pack |
| Skunk | Lavender kerchief | White back and tail markings |

[Langford’s character archive](https://sites.google.com/site/classicrangerrick/character-images-alton-langford) · [Scarlett’s scarf](https://sites.google.com/site/classicrangerrick/scarlett-fox) · [Ranger Rick’s field gear](https://rangerrick.org/About/)

Run **python build.py output-directory** to regenerate the eight GLBs and roster. The origin is at the feet, with +Y up and +Z forward. Each GLB uses an articulated hierarchy of rigid mesh parts, with shared pose pivots for the hips, chest, head, ears, shoulders, elbows, paws, knees, ankles and tail. Idle, Walk and Wave are in-place glTF clips. Each model carries its own geometry and materials.

Run **python build.py output-directory --member** to export the human-form body separately for signed-in players. The member model uses the same trunk and limb pivots and the same three animation clips.

## House integration

Generate guests into the kit's `meshes` directory and the member body into its `member` directory. Pass the kit root to the Turing property packager with `--avatar-bodies`.

The native Avatar Projector uses the admitted player's identity and guest flag to pick a body. Remote shader clients see the same body. In the isolated House, a shader player saw a text player traverse the map as a river otter. House currently moves the whole body using the existing avatar pose transform. The GLB limb animation clips are available in the kit and have yet to be driven by the House.
