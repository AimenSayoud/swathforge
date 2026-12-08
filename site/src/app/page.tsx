import { PROJECT } from '@/config/project';
import { ShowcasePage } from '@/components/ShowcasePage';
import { BiebrzaSatelliteWorkbench } from '@/components/BiebrzaSatelliteWorkbench';

export default function Page() {
  return <ShowcasePage project={PROJECT} workbench={<BiebrzaSatelliteWorkbench />} />;
}
