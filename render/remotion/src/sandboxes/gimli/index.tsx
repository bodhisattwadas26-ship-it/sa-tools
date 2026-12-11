// Standalone entry for the Gimli Glider short (keeps src/Root.tsx free for other videos)
import React from "react";
import { Composition, registerRoot } from "remotion";
import { GimliShort, GIMLI_FRAMES } from "../../videos/gimli/Gimli";

const Root: React.FC = () => (
  <>
    <Composition id="GimliShort" component={GimliShort} durationInFrames={GIMLI_FRAMES} fps={30} width={1080} height={1920} />
    <Composition id="GimliShort2K" component={GimliShort} durationInFrames={GIMLI_FRAMES} fps={30} width={1440} height={2560} />
  </>
);
registerRoot(Root);