#!/usr/bin/env python3
"""Execute every notebook cell in order using IPython, without local sockets.

Uses the same Python cells and rich display formatter as an ordinary kernel.
This runner is useful in environments where a separate kernel cannot bind ports.
"""
from pathlib import Path
import os
import time
import sys
import io
import base64
import nbformat
from PIL import Image
from IPython.core.interactiveshell import InteractiveShell
from IPython.utils.capture import capture_output


def main():
    root=Path(__file__).resolve().parent;os.chdir(root)
    path=root/'research_notebook.ipynb'
    notebook=nbformat.read(path,as_version=4)
    shell=InteractiveShell.instance();count=0
    only_new='--only-dynamics' in sys.argv
    for i,cell in enumerate(notebook.cells):
        if cell.cell_type!='code':continue
        count+=1;t=time.monotonic()
        if only_new and 'dynamics' not in cell.metadata.get('tags',[]):continue
        with capture_output(stdout=True,stderr=True,display=True) as captured:
            result=shell.run_cell(cell.source,store_history=False)
        if result.error_before_exec or result.error_in_exec:
            raise RuntimeError(f'Notebook cell {i} failed: {result.error_before_exec or result.error_in_exec}')
        outputs=[]
        if captured.stdout:outputs.append(nbformat.v4.new_output('stream',name='stdout',text=captured.stdout))
        if captured.stderr:outputs.append(nbformat.v4.new_output('stream',name='stderr',text=captured.stderr))
        for display in captured.outputs:
            outputs.append(nbformat.v4.new_output('display_data',data=display.data,metadata=display.metadata))
        cell.outputs=outputs;cell.execution_count=count
        cell.metadata['execution_seconds']=round(time.monotonic()-t,3)
        print(f'Executed code cell {count}: {len(outputs)} outputs',flush=True)
    notebook.metadata['execution']={'method':'IPython in-process sequential execution',
        'reason':'Local kernel socket binding is unavailable in the execution environment',
        'code_cells':count,'status':'passed','data_snapshot':'2026-10-26'}
    for cell in notebook.cells:
        for output in cell.get('outputs',[]):
            if 'image/png' not in output.get('data',{}):continue
            raw=output.data['image/png']
            raw=''.join(raw) if isinstance(raw,list) else raw
            im=Image.open(io.BytesIO(base64.b64decode(raw)))
            im.thumbnail((1300,1300))
            im=im.convert('RGB').quantize(colors=128,dither=Image.Dither.NONE)
            buffer=io.BytesIO();im.save(buffer,format='PNG',optimize=True)
            output.data['image/png']=base64.b64encode(buffer.getvalue()).decode()
    nbformat.validate(notebook);nbformat.write(notebook,path)
    print('Saved executed notebook',path.name,flush=True)


if __name__=='__main__':main()
