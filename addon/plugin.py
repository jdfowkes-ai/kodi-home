"""Kodi Home local lists and Kodi-library browsing interface."""

import ast
import base64
import hashlib
import json
import os
import re
import sys
import time
from datetime import date
from urllib.parse import parse_qs, parse_qsl, urlencode, urlparse, urlunparse

import xbmc
import xbmcaddon
import xbmcgui
import xbmcplugin
import xbmcvfs

from resources.lib.kodihome import LocalStore, stable_item_key


PARAMOUNT_PLUS_MARK_B64 = "iVBORw0KGgoAAAANSUhEUgAAAlgAAAH0CAYAAADhUFPUAABA9UlEQVR42u3de5RkVX33/8/uyzDDDJdRAYeraIJydUBleLzxYCaAoGhUlHiJCgreHvIw0Zj80AUuMcYbmFEjCT6aoHiLiqKgJuCNn/ESNIFI/PFoshKRixpEFBhguurz+6O+m9lzqO6uqq6qrqrzfq3Vq3p6qrqrT5/zPZ+9zz57SwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAALMR2sp3YEgAAAAAAABgtuefK9p62H5y/xpYBMMqm2AQARr1OpZQs6TxJL4+vTbNZAADAWLA9NWLvJ8XjLrZvt32t7RWj2IM1atsOAABgvtAyHY+ne5unlv8HAAAw6oHmEbZnR+j9JNtTtr9ZBKxL4/+mRuh9ztp+BHsQAACohoQ1tv/Z9oE53Czz+8m9V8fYbsRH0/Y9tg8fhZBVXMI8MLbdGvYkABKD3AGC1bZLbcdIWi/paSNSHxyPfxDvpSmpIWkHSafG/y33WKy8jZ4W2+6YyjYFAAA1DVhT8fj56CH6N9urluF9pOJjOi4N7m/7V3FpsFl8/Nz2unjOdPnaZXjfq2KbNW1/vtymAACg3uHqkLj01ogw88z4+vSgfq7tmRykFnje6+P9zBVjsPLnr1/k+0/Hz5ga0O+QL2E+M95PI7bhIYQsAADqHbBySDg/QsK98Xj5MENC9D7N2l5re3fbh9t+vO0fRc9QowhYeSzWj+I5h8dr1sb3SEN6zzmcXl7ZducPMpwCGA/MhgzUN1yllJJtr5X0A0l7qjXOaUrSvZIem1L6ge2plFKzXz8zPn2WpCdJWh0fe0taI2kvSbPx+bQWHweWx2XdKWmrpJvi859Kuis+rpb0GUmKCUv7Eq5SSs3orbpGrXFhedvdLOmQlNLteRuztwEAMOGhqviYjcfTK5fe5io9MbP9GuNUTLtwgO1/9OKaPf5f9o/xs6b69N7v33bxtfPn2XanV7YxC1UDADAhYWomj0Fa6ORezDE1VxlMftN80w4UQSmPc0pdvK9UfP7O+Jn3xc8vB7J3qnzNXHwv235nu5/ZYZCaKQbap3metya2Ufl+8zb8Zgchc8b2DHsqAADjH7hWxlil/WPs0qnFmCZXxjnZ9pvieQfYfpDt1f0IBWVwsX12m5/bi/K1Z5dhpk/bbnVsgwNim7xpnvecx4ydGs/bP7b5SgIVUB90WQPLE3amJLnf43OKcVV7qrUw8oMk7SppraSHqjW2aXdJKyStVGu807zfLmrEVkn3qTUu65eSfiXpNkk/j8/vkvThlNK/dTPmKAJWirFML5L01/GeGup+Mef8mnsknZ5S+nC327jYdgdJepFaY8N2je314Pj8QWqNt1oR286L1NGt8Z7ui+11p6RbJd0e2+6Xki5KKd08iPFa5TbmqAMAYInhLRZEfvkSxzh1Os7pLbZ37LWnKPfq2N4Yl9zcwyVCx2s3lt+zx223Y/xOw9h2L4+/FVM6AACwxB4F2V5ve9ch/LzDbN9QTCPQ6GGcU7Pykacj+Jntp/fpfeaQdYjta7p4f/l51xTzT8306T09PX7HvO2aS9x2jWLb3WD7sCH8/Xe1vb7c9wAAmOSAdbXtk/Os5QP6WXmOq31sf6vNhJ292BqPP84BoV/v3/aKeHxl5Wd18n5eWX6PPm67w+J37fT9LCRv+2/Z3qef267d+49962TbVxOwAACTHK7ySXtDnGg/E/+eGsLPXG37Y8WJvjlqASEuz03Z/mgPAeuj+fUjGFCbxes+Znv1IMNVuU/Z/kz83A2D/pkAACx3wHp/nHR/bfuAIYSsqeLz87ocI1R18SACQtGzt6Ptf5/n7rzGPF9zvGbHfvfUVALqxT2Gq+y8dn+TAYarA2Ifa9p+PwELADCJ4SoHiN1iXE8+8Z4zjBNfeSnS9qts3zbP9AzzjSG6x/abBxUQilDw2DY9bM151iKs/v9jB/ne4vM3x7ZodrjtGrGtX5X/zoO+VFf8nc8p3sfPbO/W7wAKAMByB6x80nt1MbGmYz29NcMKecX7+FKH807l//+PPHfVIHpfikHur6lc+ivD1PeKAftl6MrPfU35vfodsooJQv+jy233pWGFq+L9rol9q9zXXj2MMA8AwDADVp4d/HvFyTcHhFOGceIretF2t/2LLi4TNiPEHFnt0RlAAL2oCAU5oNwRk5GujB7A9xT/1ygCxEWD2o5FD9uRsS2aXVwe/IXt3cu/wRCC/ClFQG0UAXWGHiwAwLgGqfJjKtajm7J9TJtlVZq2r8g9L0VPSd/XritOvscuEK7aXTbMPUT/a1A9RPF9V9j+QaXX6gu2H93muU+0fVXlsuEP+nUXYZufl3vY/tc8A/Cb8/Ro5W157CDCX5t9Lb/PKyq9fHm/O6ayTybWSgQAjHKoWvTyj+2PtLnslcc3HbZYD8pSe46Kk++5bUJCNVjNtQlYl5S9OQPoHXpUbAvb/jfbzy7DYREEpouvv6i4FLbF9qMG/B4vabPt5hYIWvl55/YjnHayH8TUEvfM8/f8SD/2ZQAABh2upqohJnoHHhQfB9l+jO3j4lLXfFMf/E2sW7fB9p62HxzjaLZbEHgpPSBFQPlipQetDAhfLULOXKXH7ce2V+XvNcDeobfa3mWhQFFZy3A3238+qF624uesKubEala23T2x7TzPtv3iUnuJKsEyL+S9JvaVPWPfOTz2pfmmlLgj9sXHxL6Z99PZ6jZjdnlgaWilAD2edGPdujWS3iDptyXtpNZadbOS9oqnrpY0Ex+L2RrH5F1qra33G7XWr2tKuime8/6U0pW2p7pZX654v7tIuj7e31ZtW4vwOklnS7pC0v+Q9GZJx8T/zcX7v1fSY1JK1/dz3bziRH66pP+bUvpKDhQppcZioSM/x/ZTJB2g1pqG6tf6e8W2O1jS99Rai3Cu+Jt+VdIbJX1L0gmS3iLpsOJvOht/v4NTSnd0u+3y3zqWAXplfHkvSVNqrZO4k1rrMK5Wa23E2Q6+7Vx83BX/vine6y9jv/uRpPNSSncOYo1EAAA66RE61Pb1S1y7rpNB02+MXpSpHt5rvsT1pOjZyL0bv4m5sXau9lrEHX23FJe6GrZP63cPUbVHrOyd6uLvMNXue/XpveUettNiG+TLfrfkOxcr23jn2Ka/KXqS5mw/qdeeodgmq2IfGPR+dn3s04zLAgAsX8iKx5W2P1QJI92sWVee/PLr7isWMT6+TyFhU2UA+fqyNyg/Fr/XfnFnX35vF5bPHUBgnVrC66cGEQiK7XJh8fe5yPZ+xfuerm6XWG/yC8X23tSPcGr7+GJR7Psq+1m3+1uzEho/ZHvlIIIqAAA99Q7F529uMw/SUtb8+6HtQ5d6Yi7uGPuK7f+y/dwyQLQ7mVbCwjFxm/9/1ukEXAnQ/xnb4Jh226gSFMtt99zY5l/pQ4jMQfnQ2DeWukZiuY8ObCJZAACW0vtSzpR+7xLWrsuv+brtvZbaY1SEhAfZ/n9srytC11QXv9cq268vlvepU8A6IH73VQuF0jahNl82XBfb/kFL3XbF32Ov2EeWup/dO8yZ5gEAWEoPw8biMk4va/5dVJ7M+/TephbqeenkpF7X3o1R23aV0HvREtZIvCkGzw9sfjMAAPodsg61/f0FJqFsNx5mq+03DirMLGWc0qCWyRmnkDVK264S+t5YzDDf7OCyYDP2zSVffgYAYGiXtWzPxuPmDsfJ5JPi3bb3rY7jAebZz/IErPvGvtNJj2neFzeX++qkHHvAqGAgI2plWPP5pJS2xmDwjR0ea0mtua9WSTo+3icnJHSwqyVLOj72nUYH+03eFzfaXplS2jpJxx5AwAKG39pfGRODDrQ1XVy6eUR8tDvWGmpNILrdS+NxQ+XfwLy72yL7TDP2tXZ1//79c5CXfosbBdbkO1ABAhYwGcEqX2p7sVqzlQ9638/f+zGSVlROcM04CU7H8xptXneE7dnFZjEHUkqNuMR3RJv9uhH/no59rln5vxWxjw7reDg7jkFx+RsELGCyWvnPk/RS2yuGFF4eU3kP+YSXJH1ErSVrpov/y71qvy1p30H3LGDsGw5539g39hlp26XmHOKvj30tFYHe8+yjgwyBKyS9NI5Bid5ZAJiMk5DtI4pFjE8eZCs6Bh3P2P6nYrbt7J9tHxfPe4jtdxWDksslbF4Qz+HuLsy3n+W7VV/QZv9pxr71kHjOcbHvubJP/lPsq2lA7zFPJ3FysSj2ETQeAGD8T0K5wL+7OLl8cVAFvhhvso/tXxfTM9xp+xzbq6vhzvYTbV9d3EI/Z/sdBCx0GLDeEftM3teutv3ENsfA6tgH7yz2tV/b3qfcdwfUwPlicfy9e5ANHADA4E9AOezsbvvmomU/sFZ0cTJ7enFCuWqeNf9S5fPX2v5lvOargzrpYeL276/GPvPL2Ify18s1JatrJF5V7J9PH0TgadN7nHtqb7a9O/s3AIx/C/+M4hLK1kG2oovA9H7bd9g+rfy/+db8K06Ej7J9ebzPhw0iBGIi9u0cXh4W+8rlth9VDe7VQFYJWqfFPvr+AR8L7y7m38qXMM8oj1EAwJi07PPM2bZnbX+3MoP1/a3o4nmpjz9/NnoSHlm8n6kOXlee/F5u+2gCFhYJWEfbfnm7fWih1xaB/pGxr872+fjLi4tXe4/zZczvxnGSn0dPFgCMygkmen5m4mO6XRCJE1B1+ZDtWtEdfN9u155L3ZzwFjj5cdJBR/taL0vxVAJ96va1HR5/Z7RZjDofj0f3elwDAJYneM3a3jXu0vtEmwKfe7Kusb3O9tp4zXQf38eS1p7jpIJh7CsD6L2djmNpbRxb17RZizMfi5+IY3TX3JvFXxOThBYyxq7FnlKy7SMlPVbSjKQHS9pD0i6S9lZryZCHStpR0tpFvuWvJN0n6afx+F/x+BNJd0n6haQ7JH2GiT+B+3u+nhXH226SVqs1F9cKSfvF497xuOsi3+52SXdLulXSljgO75D0M0m3SZqTdE1K6bv52OcvAAADCljxcaDtb3hpmh085zbbJy21RwqYkOMvj5k6KY6NfhxjC/lGHOuM0wKAYYSs3JK2vbmYwHBrXIpotBl3tdAJoFm8bs72lmJS0APKnwlw/N1//B1QTF66pZiLaynH39ZiQuDN5TQmbHkAGFJLuvj8nMr4qqXI0zj8g+094/tzKzmw/fGXp0DZM46V8tjpVXnsntPuWAcADKklXdyu/rKi52mux8uF+XUX2d4hvi+zTQPtj7/cu7RDHDP52OvlsuBc0RP2shys6LkCgNFoTZ9g+5Yexn6Uz30zLWeg42Ov7El+c49jr/Jzb7F9QnlMAwBGJ2QdavvaLseANGzfbvtVuWVOyxno+Ngrl3x6VRxLjS7HYF1r+1DCFQCMZqGfjceNXbSi87iRzeX3ANDz8be5izFZ+RjdyPGHScMlEExYjfeUpMPj380OXpN7qg6NlvMcmxHoyVwcQ4dWjq2F5GP08Dh2mecKBCxgBDVTSk1Jj58vgLUp4PkYeIykPWISUy4PAt21bPIkoHvEsdTu/OIFAtTj49htsjVBwAJGr8A3be8s6XFt9u9GtKhTfK6ild2UtJOkIzkugCWdS46MY6mp7Xuw5jv+8useZ3vnOIZp4ICABYyQXJTXS1oXLeUUjw1J09q2BMd0fD23lvPjhsr3AtDd8behckw141ibjmPvjvi8UTlG18Wxy/EHAhYwovvy+vi8UbSapyX9vaSjJR0l6ZL4+lSlNX14tJ5ZcxDoTiOOncPLr8UxluKYOyqOwb+PYzIVx+lUEbA4LwHAqCgmHL0kJi3MdzD9p+3T2jz/WNvfrUx0+HPbD4n/pxUNdHbs5aVzHhLHUDnR73dtH9vmNafFsZnvNpyzfUl5LAMAllCU+1zgV9m+oVh24z22H5qfUyxUm8PYSttn2r65uGU83y7ODO5AZ8dfngNrYzHtws1xbK3Moak8BuNrD41jNC+Rc4PtVYOqDwCA7gtoDkxHRaG+2vYTqieAdieF+Hw/2xfGa98WX2OyQ6Cz4y9P8vu2OIYutL1fF8ffE+KYte2jymMaANBdQV5pe02/WpdFC/olts8uv77Q948W9Uzx7xNsv932Clq9QMfHX4pj5u15qZscvDo4/sqgdbbtl8wXynp5X/G4JvekAcCkFuIchM6w/dZ+FdLi+88u1GpepNCXa6rRega6O/a2O366aaBUQtZsH99TrjdvtX1Gv+sNAIxcEbb9Fdu32l4xqBA37NcCGL3jL3rWbrX9FRpPACY9XB1h+54Yb3EywQbAoIKe7ZOj1txj+whCFoaJHQ3Dki8Z/IGkHeLzU3M9ZPMA6GfGqtSYHaL2lLUIAMa+NZkHm+5emRKBViWAftebam95OXXE7mVNAgaJkxqGIV8C/D21lsTIszfTqgTQb9Xe8lxv1kUNKmsSAIxlSzIVkwvOFjOnN6qtyuokhADQQ73JE5pWe8sbxczys8XzqDcARraoTcV8UzPxMd3ucp/to6PQNSvL0zjfQt3B96XVCdS73kx3WG/OqNQYF/Xn6F7rGACMSvCatb1rrFH2iTYFL/dkXWN7ne218RqCFIBug9ds1JB1UVPKnquy9nwiatKuuTeLLYhBoHsUvRa0lFKy7SMlPVbSjKQHS9pD0i6S9pa0StJDJe0oae0i3/JXku6T9NN4/K94/ImkuyT9QtIdkj6TUmrwFwDqF6IkPSvqy26SVkvaV9IKSfvF497xuOsi3+52SXdLulXSlqg7d0j6maTbJM1Juial9N1c6/gLABhawIqPA21/w0vT7OA5t9k+qTrrOoBa1Js8ZuqkqAX9qCkL+UbUNsZpAViekJVblrY3FxP6bY2u+UabcVcLFcRm8bo521vi//7Z9gHlzwRQ23pzQNQER42Y60O92VpMgLy5mKiUegNg+VqWxefnVMZXLcXWePwH23vG959hiwO1rjcz8bhn1IayVvSqrFXntKttALBsLcticr+XFT1Pcz1eLsyvu8j2DvF9GfgOoFwGZ4eoEbnW9HJZcK7oCXtZDlb0XAEY1dblCbZv6WEsRPncN9OSBDBPrSl7zt/c49ir/NxbbJ9Q1jAAGOWQdajta7scE9GwfbvtV+WWKi1JAPPUmlT0Zr0qakejyzFY19o+lHAFYFwK32w8buyiVZnHUWwuvwcAdFhvNncxJivXpI3UGwwKl14woJrnKUmHx7+bHbwm91QdGi3JOTYjgA7MRc04tFJLFpJr0uFRq5jnCgQsjIVmSqkp6fHzBbA2BS3vi4+RtEdMYsrlQQALteTyJKB7RO1od17zAgHq8VGrmmxNELAwDgWvaXtnSY9rs581ooWZ4nMVrc6mpJ0kHcn+CaCLc9iRUTua2r4Ha756k1/3ONs7R82iQQcCFkZaLlLrJa2LlmOKx4akaW1bkmI6vp5bj/lxQ+V7AcBC9WZDpYY0o7ZMR625Iz5vVGrSuqhV1BsQsDA2+9T6+LxRtCKnJf29pKMlHSXpkvj6VKV1eXi0JllzEMBCGlErDi+/FjUlRY05KmrO30cNSkVdmioCFudDAKOrmHD0kpjEL9/R85+2T2vz/GNtf7cy8d/PbT8k/p9WJYB2tSYvnfOQqBnlxMbftX1sm9ecFrUo3204Z/uSsnYBwCgXvFW2byiWoXiP7Yfm5xQLt+YwttL2mbZvLm6hzrdPM4M7gHb1Js+BtbGYduHmqCUrc2gqa0587aFRk/ISOTfYXkWDDsAoF7wcmI6KwnW17SdUC2K7Ihmf72f7wnjt2+JrTP4HoF29yZMavy1qxoW29+ui3jwhapRtH1XWMAAY1RblS2yfXX59oZZhtDBnin+fYPvttlfQogSwQN1YEbXihDJ4dVBvyqB1tu2XzBfKAGCUCt/sQq3IRQpfucYYrUkAC9WM7epFNw2ySshiJncAY1P4ppfjtQCoN9QbAAAAAKhJazAx9gkAqJcAAAAAMJItsTxnzP+0fXJ8jfEJAPDAepnvmj45ambixhwAixWMi21fk0MXWwYAHtggjcdrbF9MgxTAfMUiz3K8Wyw7YdtHELIAYN5wdUTUyp/b3q2spQAnTmS55fVsSbvF538QjxQMANgmVWrkblE7y1oKANutEfjNYsHUn9peS6sMALbVynhcGzUy+2a3k50CmPyCkcdeHRMLoDaKlelPL58DANRLyfbpUSPnirp5DPUSQLuC8aEoGFuLgEWrDAC21ctqb/9c1Ezb/hABCxknzRoUgzZ/7/JxSlJT0h6S/lXSWkmO/3N8PEnSdyTNSGrE19TmUSkls9UBTGi9nJY0J2mDpKvja6mombdLOlTSz4raSr0Eal5YXle0xlz0ZNn2B9lCAHB/vfxgpUaWtfN1bCEoeiQw2a2xPSXdI2lHSeui9bSvpB0krYn/l6SXxmN5Z2nu5n6O7Vsl3SfpNkn/HZ//JFptt0i6W9JKSTfTKgMwYfVyhaSHSHpwfP6cSo0sa+drbK+Oz2+WdKeke6mXwOQUizwr+/Nt32b7btv3VlpcS7U1vufd8TOez2zGAKiX1Etg4otGPJ5UTB46V7lTcGt8NBcoDM3ieXNt7jT8ue2Typ8JANRL6iUwyUUj3yF4qO0ftxk3sJTWmON7Hlr+LACgXlIvgToVjX1sf6vNYPZu5dd+y/Y+FAug62OSO7iplwAmrGistv2pOOAbPRSL/JpP5YGcFAugp2Ny1vYsW4J6CWBCikZ8/q4eikZ+7rvafU8AHR2HU7Z3sP0/ImTRm0W9BDABRSMVgzn/rIvu7/ycPytOEgzQBLoMV/H4PNtH5mOSLTPSYbhf9ZK/c81wgqyZmHMlH+z35TrSSa2Jx/vitVMppSZbFOj8ZJ1Sato+TNLhkv4pvsY8SKNbL5t9rJf8nQlYqIGGWhPePbGL/SC3vjbG5w02I9Dd+TouEZ0j6e844Y5dvdxYqYWdnFufSL0kYKE+regUhX0XtdbMqhYMq7V+VrPSUsv7yiGS1qWUTJc30PFxN51SakjaJOk3KaXvxdfoBR6Perkual/1vDlfvcy18VBJu1AvgXoUjDye4MkxTqBZTJo3t8BYAhfPPT6fNNiiQMfH3GExyeQjmcF7fIJxPB5fqZWL1cv83DnbTy73A9QHf/D6/s0frdY6WrkF3Yh/3y3pTySdqtaK8NNFCy13lR9VaaUBmKcHpDhO/kbSFSmlG8QYxnGR/3ZHadulvlwPp6NGnho18+74Wr4cmJ/zaM63QL1aZB+IFtY9RevrS7bXF899mO2Li/+/N17zxWiBE7CAzo63c+MYehi9V+MVkOPji1H77i3q4cW2H1Y8d33U0OyeeM0Hyn0BwGQXjVnb3yu6u39i+7TypFCZA+ZE2/9SFI6f2N6laKEDeOBxli8NHhHHzfs40Y5XuIrHXaLmZf9i+8QF6uVpxfObUWuZUBaoScHYt2iJXWx733xCKFvW0XLLLfCdbb+teN3jOVkAC/Z8TNteY/ta23fa3p/eq7H6G+ba9/iiB/9ttncuglUqA3URqvctev/vLWosDVJgwgvGi23fUG2FLfa6+HyD7e/YPi/+PcOWBeY91t4WJ9m/oEEydn/DmXg8L2rehh7q5YlRa1/M3x+Y8FZ1PD7W9rp2rbDFWuTx+Y62n0hrDGh7rORejN+1fZ/tX9p+BL1X41kzo9btuIR6uc72Y8saDKAmrexeTh4A5j2xJttrbf8oeq8+2OvxhtELzoOusQDGvFAspSVFSxxY+IRq+/9EuNpS9F5wzFAvAQBAj+HqlOKOs48TrgAAAHoLV/nS4N62by7mTHoMAQsAAKC3gJV7rz5P7xUAAED/wtUZxXp09F4BAAD0GK7ylAwH2/617a0Rsj5BuAIAAOg+XOXZ2qdtfy2C1VZ6rwAAAHoPWPnS4BuKJVHovQKACS36U8wWDAz+OIvHDTHX1ZztBr1X6HF/Yq4sAAAnw2jIrLH9r9FrdR+9VwAw2S3q4/I6gwAGcqzlS4PvKsZdMe8VlrJPrbN9HPsOMLqt6lnbP7T9svJEAKDv4erECFVzxZ2DzHuFXvenl0XtnmWIBzBiB2kErGOj0F+ZZ5Zm6wB9bcQk2w+y/e9xrDXio2n7aBo26HGfujL2p2Pz3alsHWA0DtJ8efCjxaWKI2hNAwPpbfhIMaHoXHz+DzEui+MN3dbtI6JmN21/lLoNjN5B+lsx0WEjCv57aU0DfQ9XpxThqln0Xm3keEOP+9R7i97QX9v+LUIWsPwHaLI9E5+fU7mb6ee2dyvueOJyIdD7cZZs72/71iJUlb1X3GaPbvanqXjcLWp1WbvPiefNULeBIQWpGGv1gLBke0fbPypaQbnwv7rN95qK7zOTwxmABY+93NPwhaL3yvReoYP9Z6as3W3+/9XFPpWvPvzI9o7zhLJpghcwnAN355iL5+VxYDYrhf/7cfvv2rg7hUAFdHec5XD1mkq4ovcKvdbt2ajJ66JGN4twlWv4y6O270zdHl+k4BFvPaeUbPvJkp4paZWkNZJ2k/RgSbtKWitpJ0mz8/w9fyXpPkk/lTQXj3dK+kU8/nVK6eb8s9jqwP3H31RKqWn7YEnfieMvxUczHo9NKV1pezql1GCroajbe0o6vajZayTtLWkmHldEDX/At5C0VdJvJN0eNfy2omZvkfTZlNI3qNvAEg7U6Bbew/Yl7l5zgf9rxNwrK2h9A22PvWnbK21/nd4rdBvOo7a+rOid6rZGz+eSOCcwthZYaqEvPt9UhKM8e3RzkYO0WXRB58Vob4hWOYD2x12+NHhOJVQx9grd7ksHR83NC4I3uqjbzaj1OaRtanduALDE1nR8fortu9sU/cXk537d9j6cGID5ex/isVzIuUnvFZYQ1Pdp0xPaTd2+2/Yp+XsSroDBHaxPsn1jD13MF9leRbgCFmzMVBdybtB7hT7U7VVRg7sd4nGj7SexvwGDP1jzvFcH2v5e5Q6U+bqZt9p+Y7WFDmDek+G72vQ20HuFXverqeLzN1aGeMw3RrYZNf7AsvYDGOzBOhuPm+Ng3LpIC+hu2/uyxhXQUbgqF3Jutjnp/S69Cehl/4oavG8xzGO+gJVr+uay5gMYzsG6g+1r21zCqLaKcqv7VFpBwLzH03wLObvy+T/FXEb0XqHbfSxffTi1Te9os02Yd9T4Hdh644kiMYYngvh0L0mPiM/z1xrafp4eqTWniiQdxtYD5q+FMZ/QZkkPj2OpXX18Z0ppTswhiN4dVqnNzaJuNyo1/RFR67lrkICFIf7NHi1pdRycOUxNS7ol/j1VBC5JOjxa3UyGCGzfaJlOKTXiLq0XxDFSXv7Lx9P3JF0aE5ByHKFbjajBhxchKgf5ZtTu6WKfa0aNfzTnawIWhiMHpg3aNuPvdByM75O0XtIJkq6Nr0/HQfxoSetihmFaQsC2XoGm7f0lvbsIU+28PaV0n+i9Qg/7WfSQrota3Cjq87VRs9dHDW/G17dGjd9Qqf0ABnWgxm3klxfX66+2/cTK81bbPtf2ncU1/eNyi50tCY6lBRdyro6FuYZVD7CEfS3vZ8cV+9SdUaNXV577xKjp2eXM2g4Mp7Ut27vYvsv2f8fs7vnr09U7BW2vt31FHKjnxtcY6A6Op/kXcm4XsJ5L4wRL2NfyAPdzY3+6wvb6cl+sBP4Utf2/o9bvUp4DAPT/IM0zTD/F9t/Z/q1qS7xd6zz+/UrbF8ZK7rTCwbGk+5cxubOYgoHeKwxkf4vae6HtV1aDVTX4F43m34pa/5RyvwXQ/4M0H3Rrq63wRQ7ssueL3ivU/jhaYCFneq8wqP1upuyJWiwsVRrIa8tzAIAhtcI7fC4nB0CLLuRM7xWGsv/1u8YD6FMLfJivAyatUTLPQs70XoHaDQBAtyepRRZypvcKAACgy4C10ELO9F4BAAD0GK7mW8i5Gq6+H71XXJoBAABoE64WW8jZbRZHf1UZzAAAALB9wMq9Vx/p4NJg0/aPbe+UgxlbEAAAoH24OmWRcFX+36vL1wIAAGBbuMqXBve3fes8s7W3671aQ+8VAABA+3C12ELO9F4BAAB0EbA6Wch5KL1XnSyLAgAAMOrhqpOFnIfSe1VZT45LjgAAYCzDVacLOQ+09ypmjM+9aNO21xOyAADAuAasThZyHljvVTn2K/79FNv/ED1pR+bwNeIBlcuZAADg/nDQ6ULOfe+9ahOsDrL98crP+9f4OVOj3pNFTxsAAOhmIee+917Znik+39P2X9j+TXzvvCzP1vj3B5byswYdqGzvY/tJhCwAAHB/yOlgIedq79X/7bX3KsZW5WCyxvbrbN9c/Iyt8wS6F4xSyKpMafH5+B3GoqcNAAAMLiB0upBzu7BzVrdhpxzAHv9+nu3rK8Gq3c9vRrC7zfZB+XuNUDg9p3iv541SCAQAAMMNB/nS4B62/6MIMp30Xt1q+6Gd9l61GWd1nO2rKqGtk59t29+2vcNy9xJVwmkjfoeG7btsHzwqIRAAACxPQPhYh5cGy+ecU36PLoLVetufrHy/hjuXf/6fd/LzB7jt8k0Bj7L9s6KHLb+/Lyzn+wMAAMsbrl7QRbgqe6/2WGxagkqw2sv2u6N3x5Uw0o1m8boTlyPEFD1/O9r+Tpvtlz9/NiELAID6hKvc+/LwGNPU7ODyXMe9V5VgtbPtP7V9ywID2LuVe7xutL13+TsNOZx+YJ7fp7wJYCcGvAMAMPnhKs/WnjpcyLnj3qsIElPFv19k+4ddjrPq9lLh/ZfihhFiinB11iLbLn/9LQuFUQAAMBkBKweETV2EqwV7r+YZwH71gIJVu/f0+mGEmGLbHW37vkV+rzwm604GvAMAMNnhKl8aPCQm82x0GHza9l61CVaPs/3pyusaHpwcYu6xvWGQIabYdvvY/kmXk7Ey4B0AgAkNV+VCzt/uMCDM13s1UwlW+9l+bwSdMvgMQ/4519teO4jxTsW2m7X9tR57/hjwDgDABAasfHnr3C4DQu69+ln0Xs0UM7DnAey3tgkUw5R/5gcHEWKKbXd+D78jA94BAJjwcPXkDhdybhde3lTp0TmtMoB964DGWXUbsk7rZ8gqZmo/dQkBkgHvAABMWLjK46VW2/5Bl5cG8/P+2/au8f2Ot/2PQxjA3ut4rN/YPiTe69QSt10ed7W+yzFrDHgHAGDCA1buvXpPDz0weZb1TbYPtX35EAewL2U81ndiEtCeL8flJYDisugPuwymDHgHAKAG4erEJfQ23WH7w3FpcdgD2HuRJ/18V/zuMz2Gq7ztLu3T5KgMeAe6wEBFAKMarlLUqN0kfUvSw/pQtxqSRj0UWFJT0pSkZ6WUPmt7OqXU6GLbzaSU5uKuyXMlzUma6cN7a8b2/7Gkx0i6S5JTSmaPBbbHNXQAI1ufUkpNSe+WtH9xcu81GHgMwlUOkFPx+Je2904pNTod8xRhbM72cyJc9TNUTsW2/G1JfxJ/H84jwDwHMgCMlNxjY/sFkj6i8eh56rf8O39Z0ok5KC7UW2R7KqXUtH2gpG9K2nUAtd7xsUXShpTS9fnnsucC27dGAGCUwtVUhKuHS9ocJ/M61qrpCFnHSXpdXCKcWmC75bm9dpL0UUlrY9v1uyGd4vuulvQ2GusAAQvA6IerJCnF42ZJD9LSLg1OQo1uSHqT7SdF8JyvJy/3Iv2lpPXxukHV+Bz+TrT97EXeF0DAAoDlrknRU3OWWpfF6nhpsJQH+q+Q9Fe2H9TKodtP3VBcUt0k6YVqDWqfHsJ7s6S3Rq+ZmeEdIGABGDHFpcFDJL1J2+6ko063guaBkt4TvVTTbcLV70r68yGGUga8A4u0QABgucNVvnNuVtLXJG0gYD1AnmrhjJTSX8clOceg9r0lfVvSXkPebgx4BxZogQDAsteiuDT4JxGuBjl+aFxNR3h6p+1H50HvtleqdaflXsuw3RjwDhCwAIyi4hLXkyW9nnC1YJiRpJ0kfcD2jimlOUnvlHS0hjPuar7gx4B3YJ4DFgCWI1zlQdyrJH1H0sHi0uBi8hirP5N0vaRLtPw3AzDDO0DAAjBCASv3Xr1H0mvEXYMdbzptW1JnekTq+f3BL6V0drfL+wAELADob7g6UdIXtO3SIHVpvEMfA94B0Q0PYHnCVWo9eA9J79G22doJV92HmlFqsDPgHSBgAVjO2tPHhZzrbNS2GQPeAVoXwPAVg7prOwCYhZwnHgPeAdGDBQw1XKWUnFJqppRse6qG24CFnOtxXmGGd3AgsAmAoQSLmQhVr7L9EdsrYwbu6RptAxZyrl/I+kPbB0eo5nwDAhaAvgaL6ZTSnO2jJb1d0gskfdX2I2o2RoWFnOuDAe/gIGATAAMNV1PRU/VISVeptZzJVrXW3LtR0qkppSsjZDUndZxKsR0OkfQtSTtG/aEGTbYcop+TUvo0c2OBgAWgL6EiPt1FrQWMDytOOPnxXkl/lFJ6X76ENmnzBrGQc60x4B21RYEDBhcqclj6UCVcSdsW7l0h6b223ydphwkdl8VCzvU+xzDgHbVEDxYwmICVpyI4X60xR3OSZto9VduWO/mGpBemlG6clEsplYWcv6xWLxYTitbscBAzvKOmrQsA/Q0VMxEqzoxw1ZgnXOVGznQEsCdL+prtDXnwe/SEjet2yLO1r5b0l5JWinFXdW3IM+AdBCwASwoV+Y7Bp0t6lzq/HDYTz324pKtsvyz3YI3x7e25l+LPJR0sLg3WGTO8o5YtCwD9C1cN24epNZh7V3U/kWY5RuUdKaU/Lr/3GG4LFnJGuW8z4B21QWsS6E+gyDOU7yXpk5LWqrdZyqfidQ1Jr7P9OdvrxqnFz0LOWGDfZsA7aoOCB/QnUCS1xhhdIelo9WcSzfw9fqjW4Pfvx/iuuRHfHrn36mOSThETiqLYPcSAd9SoRQFgicdRnCA2R7ia61OgyONWDlRr5vfnxfiuqVEd/F5ZyJlwhXaNega8g4AFYNFAke8YPEfSaZp/OoalhKympJ0lfdz2OaO6WHRxmXT/CJtcAsJCDQcGvGPiWxMAeg9Xc7ZfKOnDGmxvTb60MqXWGK9XpZRuG5VLhsVs7UnS5ZKOFb1XmB8D3jHxaF0CvQWKPB3DUZIuVG8D2rttDE2p1UP2XLWmcjgw3sMohJg8W/uZhCt0eO5hwDsmGj1YQPfhKi9c/HBJX5e0t4Z7OSxfhrxF0itSSpct52LRxfZ4tKT/V9IqcdcgOth1xIB3THgrAkDnYSJPQbBG0qciXA17As08Kek6SZ+zfXZKqbEc47LyYHvbKyVdJGmNmK0dnTfwGfAOAhZAuGqNM4peog9LOlzLdyksD363pPNsX2R79TIsFp17HM6W9DgxWzu6348Z8I6JbUEA6Cxg5UHt75D0Wo3GOKNysejvSHpBSunfhzHzezElw9GSrioabdQVdIMB75hItDSB7sLVmRGu+jXXVT8aSbkXYINa82VtHPRi0cWl0p0kvS/eA5cG0et5iAHvmDgUQ6DzcPVUSZdp2x19o3b85B61eyX9UUrpfXmW+X4PHC56ry6UdIa4axBL3KXEgHcQsIBahat8h9xBkr4qaTcNfkqGpciXW5Kkv4ygdU8/LxnOs5Az4Qr9aiBcnlJ62rgtcA4QsIDuw9U6SVdKOkjjMTt5OS7rG2qtY3hjP05YxSXHh0r6rqS9qCUYQMh6Tkrp04QsjDOucwPzB4kU0w9cHOFqbkyOmTwua07SkyV9zfaGPo3LyndRnq9t838RrtDPfdeS3hrj+zyq624CBCyg9yDRkHSBpI3q/xqDw5Dny3q4WjO/vyz3BvQyX1ZxafClYiFnDO6cxIB3TExrAcD2QSIPaj9b0nljGq5K5UnqHSmlPy4DU4fbJF8u3V/S9yTtSg3BoA5BMeAdE9JaAPDAcPXcCFeT0EszFSeshqTX2f6c7XWdTupYXC6dUWvdxbXx/QhXGFTDnxneQcACJihclQs4f1Dben4mobiX82WdpNYlwyMiZC3WO9duIWdqBwaJGd4xEUUXIFxtuwS2j6RvStpH43HHYC9yr9yvJZ2eUvpEjMl6wOzZLOSMZcQM7xhrtEJBuNq2YPFqSZ+McDXJvTR5HcOdJX3c9jkppWZ1sWgWcsYInJ8Y8A4CFjDG4SoPoP2gpKM0OsvgDPrYz/NlnWv7E7YfHL1V+ZIhCzljVELWH9o+OC4Vsg+CgAWMgTz1wHmSnqvxv2OwG3nJn7n43a+yfWCMQ1tRLOT8p4QrLOM+yoB3jO3OC9RSccfgKyS9X/We1ykHy1skvTKl9DnbayT9o6RDNbnj0TAemOEdBCxgzMLVRkmflzQrBm+XAfNP1Zqg9OURvhLbB8uIAe8YO7RIUcdwNRXh6iC1lsFZKQZvK8LV1vh8X0mXSfqyWj1b07F96DXAcp2rGPCOsUJrFHUMV03bu0v6qsZnAedhyJcJL0wpvbLYZr8j6XRJz9a2Hq48JosagqEdvmKGdxCwgJEMV/ky16ykSyUdr3oNau8kXF0m6XmS7ott1ciXYWIC1rMqQSvfcUktwTDky9iXp5SexlgsELCA0QhYedzV+yW9gnDVNlydIukeSSqC1VT8u1kErf8t6RlqXV4laGE5QhYD3kHAAkYgXOXpGF4r6R2EqweEqy9Iem5Kact8l13aBK2DJb1S0h9I2omghSFhwDsIWMCIhatnqnVpkPFD24erf5F0TErpV52MaWkTtB4l6TWVoMU2xiDlXqw/SymdTS8WCFjA8oWrwyV9Q60JC9n3t52grpN0Qkrppm4HDEfQSvnEFkHrJRG01hG0MMhDWwx4BwELWLZwle8Y3FvS19Wa14k7BvsQrhYJWuvUuuvwjErQSmx7DGA/ZsA7CFjAEMNVntdqlaQr1VpjsM4ztVdPSjdKekJK6cZ+nZgiaE2llOYqQet0SXsStDDA/ZkB7yBgAUMKWPnS4IclvVAMape29d7dpFbP1XWDOCEVC2jnHq3d1Jr64dWSHkXQQp/3aQa8YyRR3DCJ4WqmWMCZcDXEcCW1pneI7Z/iZ/wipfReSUeqNRj+/4tehzw7N+NmsJRzGDO8YyTRg4VJDFdztk+T9AFxWbAMVz+XdGxK6dphXkqJHq3p4tLhTpJeJOnFEbpUhCxOjuh6FxMD3kHAAgZ6Is+XBY+WdIVYY7AMV1skPSul9KUcQpfh71MNWtNqzQp/llpj5PL7NaEYXWLAOwhYwIBO3vmOwUdKukrSXuKOQccxvkXSKSmly5YrXPUQtIBeQxYD3kHAAvoVriJM7Crpa5IOE5cG82WTe0cpXLX5200Xg+FnJD1drWWMjmXPRpcY8I6RwngHjHu4ypcApyX9LeHq/nCVe+9eE+FqdtTClSQV4Wo6pTSXUro0pXScWusc3hW/C9Dp+YwB7yBgAf3ah+Mk/S61ej/mCFf3j2HalFL6YPRcbR3lNx1j56ZsT9veUa1pHXYgYKHHkPWHtg/O+xWbBQQsoJsksW06hrMknalWzxXTMbSO600ppQtyz9AY/C3zcIUVkj4m6fnaNpUD0HFWj1C+WtLbiq8By7IzAuMYrvIdg8+Q9Fmx5p20bb6vN6SU3jKKY64WCFcpblL4jKTfE3OXYWkY8A4CFrCEcLVe0lfUGtxu1bu3I59QLkgpbRqXE0olXF0g6X8TrtAHDHjHsqP7HeMWrqYiXO0l6TOS1hKuHhCu8jiUcQpX50e44jIv+nVuY8A7lhU9WBincJXvGFyp1kSiR4s7BnNvz7tTSmflKStGvaXeJlydxd8S/d7NxAzvWOaUD4zN/hrFcXOEq7rfMZjD1aWEK6BtBwID3kHAAhY5Kec7Bs+RdJoYp5N//8skvYBwBbQ1HfvXibafHTWEfQ1DS/jAOISrOdsvknQxJ+TtwtUpKaUtttM4DOAtblAgXGFYGPCOZUEPFsbhhDwXCzhfKNYXzOHq20W4mhqzcPXHhCsM+TzHgHcMHT1YGOUTcl7AeX9JV4sFnHMguU7SiSmln47LoN0iXJ0l6XwxbxmGvAuKAe9YhmQPjGS4aj14rVrTMexVnJTrHq5OGPNw1SRcYRk6ExjwDgIWah+u8kBoS/qQpPWq9+Wk/LvfEOHqpggt4xquEic3LAMGvIOABQphFL93SHqG6j0dQw5XN0l6dhGuxmGWdsIVRk3uyXqr7Z1au6nZH0HAwuQr7hg8U9JrVe/pGJpFuDohxo2MS7iaIVxhRM95DHjH0NI8MGrh6qlqTUGQVN+xOrnw3yzpqSml68YoXM2mlLbafqGkD4sB7RixXVQMeMeQ0jwwCiflqQhXh0j6G7V6bura45HD1RZJz49wNTNGPVdbbZ8k6a8IVxjRjgUGvIOAhdqEq6btdZI+JWl31XcBZxfh6pSU0tdzz96YhKu5CFcfl7Qj4QojigHvGEqSB5bzpJwvA+4g6XOSNqq+467ypYt7JP1+SumyMQ5Xq8SksBhtzPCOgaL4Ydn3wbj0tZlwdX/v1UsjXM0SroCBnv8Y8A4CFiYwUWy70+xs1XsB5zJcbUopfTKPZSJcAUMJWX9o++CoR+y76AsuEWK5T8zPlfQJ1XcwtLVtOoZNKaULxmwqhjnbG9W665NwhXGU55q7PKX0tHE5/kDAAtqdmPMElEdJujJOzHW9YzAX9z9KKZ0/hpOIHibpS5LWEa4wAcfhc1JKnyZkgYCFcQxX+Y7BfSR9U9I+NT4x56J+fkrpj8Y0XF0hFuHG+GPAO/qOgohhnphT68E7SfpshKu6LuCcw9UFOVxFkR/HcFXnRbgxOedCBryjr+jBwjDD1VScnD8p6WTVd1B7/r0vSCltikG1I99aXiBcMX8QJqJMiRne0efUDgxDPjm/PcJVo6bhamv83h+JcDVNuAJGpsOBGd7R1x0KGPTJOd9t9gpJ76/xiTn3XF0m6fcl3SupOUbh6mBJXyZcYcIx4B0ELIxVuDpe0qWSZlXP6RjKcHVKSmmL7TRG4WovSVdJeiThChOOAe/oCy4RYpAn57yA80GS/lbSStVzOoYcrq4swtXUmIWrKwhXqNF5kQHvWDJ6sDDIcNW0vbukr0o6SPW8lT8HkuskHZ9SumUcBs62CVeHEa5QpxImBryjD0kd6PfJOUlKtleq1XN1kFq9OHUOVycQroCx6nxgwDsIWBi9/SoGhV4g6XjVczqGHEiuj3B1UwSXUQ9XU4QrQIp9viHpRNvPjuOC4wBdpXSgnyfo3PvxOklvr3m4uknS76SUbhiHO5GKy7p7S7qccAUw4B1L6GlgE6CPJ+iZCFcnR7iq48m5WYSrE8YwXK2S9HcRruYIV+AcyYB39IYeLPTrBJ17ro6Q9DVJa2q4j+Xim8PVdWMYrj4u6STVd5Z94AGHiBjwjh7TOdCPE3QjFnD+rKSdoiDVMVzdKemkCFczhCtgIjoiGPAOAhaGfoJO8bha0idVzwWcc7jaIun5KaXv5wlWCVfARGDAO3pK5sBSTtL50uCHJb2whifoPNj1HrUmEb1sTMJVSimZcAV01ZBiwDs6Rg8WlnKSzoPaz6txuHK0bH9/nMKVWvOUEa6A7s6XDHhHx+jBwlLC1Zzt0yR9QPW7YzCHqylJZ6aU3jNO4SouDX5G0u8RroCuj3sGvKOjRA70Gq42Stqs+o25KsPVpjENVxcQroCeOiUY8I6Odxagm5N0Hhj9SLXWGFyn+q0xmHvrNqWULhiTqRjKcHW+pLPEJKLAUmvAc1JKnx6HGgACFkY8XEXrbTdJV0k6pIbhKvf4vCWl9IYx7LkiXAFLx4B3LIpLhOjqJB0n5b+JcFW3BZwbEa4uiHA1TbgCanvuZMA7FkQPFjo9UedxV38h6UzVb+zOXBGuNuXevFFusRKugMEeYmLAOxZJ4UCn4eq1NQ9XF0a4mtZ4XA6YIlwBA+2gYMA7FtxBgIXCVZ5I9BlqLYOT7xisy76Tw9Vlkp4n6b5xCFfF3+2Po/gTroDBYMA7CFjo+SS9XtJXJO2qbdMT1C1cnaLWbO0ao3B1lqTzaxiKgWFiwDva4hIh5jtJ5wWc95L0GUlraxquvqDWEjhbWtlq7MJVk3AFDPw8yoB3PABFF+1O0vmOwZWSrpB0tOp1iSmHq3+RdExK6VfjMHh1nnCVOM6BwR9+YsA72iRv4AH7RRSGCyNczdUoXOWpGK6T9DTCFYAOMOAdBCwseqLOCzifK+lFqtcdg7mX7jpJJ6SUbhqTcDVDuAKW3XTUkBNtPzuOSW4sqXnqBsoTdV0XcM6/642SnpBSunFMlsCZTSlttf1CSR8WA9qB5cSAd9yPHizkE/V0hKuj1VrAuU4DNZsRrm5S67LguISrmQhXJ0n6K8IVMBLnVAa8Q6IQI07UeULK/SVdLWmvGgWs/HvepNZlwevGKFzNRbj6uKRVao0B4ZgGlvnwFAPeQbJGXvLF9lq1pmPYS9t6QuoSrn4u6cQxD1dNwhUwEhjwDgIW4er+teos6UOS1qs+465yuNoi6cUppWvzYPExDVccy8DoYMA7KMp1//vHgX++pGeoPtMxuAhXp6SUvpSDC+EKQJ/knqy32t6pdQibniwCFiY+YWy7tf9MbVsIuA7TMZTjI05JKV02ZuFqI+EKGJvzKwPea56wUb9wlSelfLpa466S6nH3mbXtjsHTUkofzNMcjMnf6zBJX5K0jnAFjF2DjgHvNUzYqGe4OkzS30bYqMOklLnQTUvaFOFqZszC1RWEK2CsMOCdgIWahKs85mqdpE+qXgs451CyKaV0QZ73a8zCVZ3u8AQmBQPea5yuUY9wlS8D7iDpc5I2qj53DOblft6QUnrLmIy5mi9cUZiB8WzgMcN7zdASrtHfOqYg2Bzhqi53DObB+xdEuJomXAFYhnMtA95rhh6sGijuQDtb0nmqzwLOOZRckFLalCdVHeVWYxGuDpb0ZcIVMDmlWAx4r12qRj3C1QsjXNVlOobcQ/fuMQxXe0n6NOEKmCgMeK/hHxyTG67yCfsoSVeqNXdSHe4YzD10l6aUnjWG4eoKSYcRroCJlI/r56SUPj0Oy3OBgIXtT9h5AeeHS/q6pL1Vj9v7c7i6TNIpku4lXAEYIQx4rwkuEU5muEqtB6+R9KkIV3W4vX+7cJVS2kK4AjCC510GvNcAPViTGa7yfFeXSnpmTU7YOVx9W9JTUkpbRn0AadHLSLgCalaqxYD3WiRpTJbcI/KOGoWrPHD/Okknj1m42ptwBdQOA95r8kfGpDSJtt0x+ApJ71c9pmPIoeQ6SSeklG4ao3C1StJXJB2l+kydAeCB9YsB7wQsjMFJ+3clXSppVpO/gHMzfs8bJP1OhKuRLlC2U0rJtldI+rik31NrID7hCqif7Qa8p5TuzjWCTUPAwmidtB+vVo/IDjX69W+SdHxK6QfjEK7imNtd0sck/U/2XgDhfZLOlJToxZoMtJonJ2RNq7UEzufU6hGZ9LE8jtbfu8YhXN3fomn1Mj5V0u2SLuYYBCjf8bijpF1SSrfTiwWMVsBKNf7dp/hbAaCOY6Qa1GyCiTs4U832X4/jrc3jFgoBDKGgMU0DAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAMAn+fzDPR+NEr+idAAAAAElFTkSuQmCC"


ADDON_ID = "plugin.video.kodihome"
PLUGIN_URL = "plugin://%s/" % ADDON_ID
YOUTUBE_PUBLIC_FEED_PATH = "plugin://plugin.video.youtube/special/popular_right_now"
BBC_IPLAYER_POPULAR_FEED_PATH = "plugin://plugin.video.iplayerwww/?mode=105"
APP_FEED_PATH_RE = re.compile(r"^plugin://[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_./%?=&+%-]*)?$")
HANDLE = int(sys.argv[1])
PLUGIN_STARTED = time.perf_counter()

TMDB_HELPER_BASE = "plugin://plugin.video.themoviedb.helper/"
TMDB_ON_DECK_SOURCES = (
    ("In-progress films", {"info": "sync_inprogress", "tmdb_type": "movie"}),
    ("In-progress episodes", {"info": "sync_ondeck", "tmdb_type": "tv"}),
    ("Next episodes", {"info": "sync_nextepisodes", "tmdb_type": "tv"}),
)


def _perf(event, started=None, **fields):
    """Write one compact performance record only while Kodi debug is enabled."""
    if not xbmc.getCondVisibility("System.GetBool(debug.showloginfo)"):
        return
    if started is not None:
        fields["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 1)
    payload = " ".join("%s=%s" % (key, str(value).replace(" ", "_"))
                       for key, value in sorted(fields.items()))
    xbmc.log("Kodi Home PERF event=%s%s" % (event, (" " + payload) if payload else ""),
             xbmc.LOGINFO)


APP_BACKGROUND_STUDIO_MATCHERS = {
    "netflix": ("netflix",),
    "disney+": ("disney+", "disney plus", "walt disney", "disney studios", "pixar", "marvel", "lucasfilm", "national geographic"),
    "prime video": ("prime video", "amazon studios", "amazon"),
    "amazon prime video": ("prime video", "amazon studios", "amazon"),
    "apple tv": ("apple tv+", "apple tv", "apple studios", "apple original"),
    "apple tv+": ("apple tv+", "apple tv", "apple studios", "apple original"),
    "bbc iplayer": ("bbc",),
    "itvx": ("itv",),
    "channel 4": ("channel 4", "all 4"),
    "all 4": ("channel 4", "all 4"),
    "5": ("channel 5",),
    "channel 5": ("channel 5",),
    "paramount+": ("paramount+", "paramount plus", "paramount pictures", "nickelodeon"),
    "discovery+": ("discovery+", "discovery plus", "discovery channel"),
    "now": ("sky",),
    "youtube": ("youtube originals", "youtube"),
    "youtube kids": ("youtube originals", "youtube"),
}

APP_PACKAGE_MATCHER_NAMES = {
    "com.apple.atve.androidtv.appletv": "apple tv",
    "com.disney.disneyplus": "disney+",
    "com.netflix.ninja": "netflix",
    "com.amazon.amazonvideo.livingroom": "prime video",
    "com.google.android.youtube.tv": "youtube",
    "com.google.android.youtube.tvkids": "youtube kids",
    "com.bbc.iplayer": "bbc iplayer",
    "air.itvmobileplayer": "itvx",
    "com.itv.itvx": "itvx",
    "com.channel4.android": "channel 4",
    "com.paramountplus": "paramount+",
}


def _app_match_terms(app):
    """Resolve studio/network terms by display name, then Android package."""
    app_name = str(app.get("title") or "").strip().casefold()
    terms = APP_BACKGROUND_STUDIO_MATCHERS.get(app_name, ())
    if terms:
        return terms
    package_name = str(app.get("package_name") or "").strip().casefold()
    package_matcher = APP_PACKAGE_MATCHER_NAMES.get(package_name, "")
    if not package_matcher:
        # Older saved app rows can retain the package name as their title.
        package_matcher = APP_PACKAGE_MATCHER_NAMES.get(app_name, "")
    return APP_BACKGROUND_STUDIO_MATCHERS.get(package_matcher, ())


def _app_spotlight_feed_path(app):
    """Only explicitly selected sources drive launcher hero content."""
    path = str(app.get("feed_path") or "").strip()
    if not path:
        return ""
    if path.lower().startswith("videodb://") or "plugin.video.kodihome" in path.lower():
        return path
    return _url(action="app_filtered_feed", path=path)


def _app_selected_studios(app):
    selected = app.get("studio_filter") or []
    if isinstance(selected, str):
        try:
            selected = json.loads(selected)
        except (TypeError, ValueError):
            selected = [selected]
    if not isinstance(selected, (list, tuple)):
        selected = [selected]
    return [str(studio).strip() for studio in selected if str(studio).strip()]
ADDON = xbmcaddon.Addon(ADDON_ID)
STORE = LocalStore(ADDON)
_LOCAL_PROGRESS_CACHE = None
_LOCAL_PROGRESS_INDEX = None


def _ensure_background_service():
    """Recover when Kodi has not launched the add-on service extension."""
    home = xbmcgui.Window(10000)
    now = time.time()
    try:
        heartbeat = float(home.getProperty("KodiHome.DiagnosticHeartbeat") or 0)
        launch = float(home.getProperty("KodiHome.ServiceLaunch") or 0)
    except ValueError:
        heartbeat, launch = 0, 0
    if now - heartbeat < 5 or now - launch < 15:
        return
    home.setProperty("KodiHome.ServiceLaunch", str(now))
    service_path = os.path.join(ADDON.getAddonInfo("path"), "service.py")
    xbmc.log("Kodi Home: background service heartbeat missing; starting fallback", xbmc.LOGWARNING)
    xbmc.executebuiltin('RunScript("%s")' % service_path.replace('"', '\\"'))


_ensure_background_service()




def _kodi_favourites_browse():
    """Expose original favourite folder paths for the widget source picker."""
    rows = _rpc("Favourites.GetFavourites", {
        "properties": ["path", "thumbnail", "window", "windowparameter"]
    }).get("favourites", [])
    eligible = 0
    for row in rows:
        target = str(row.get("windowparameter") or row.get("path") or "")
        if row.get("type") == "window" and target.startswith(("plugin://", "videodb://", "library://", "special://", "musicdb://")):
            eligible += 1
            _folder(str(row.get("title") or "Favourite"), target,
                    {"thumb": row.get("thumbnail") or ""})
    xbmcgui.Window(10000).setProperty("KodiHome.DiagnosticFavouriteBrowse", "%d/%d" % (eligible, len(rows)))
    _finish()


def _kodi_favourites():
    """List every favourite saved by Kodi, preserving its thumbnail and type."""
    try:
        rows = _rpc(
            "Favourites.GetFavourites",
            {
                "properties": ["path", "thumbnail", "window", "windowparameter"],
            },
        ).get("favourites", [])
    except Exception as exc:
        xbmc.log("Kodi Home: could not read Kodi favourites: %s" % exc, xbmc.LOGERROR)
        _notify("Couldn't load Kodi Favourites")
        _finish()
        return

    for index, row in enumerate(rows):
        title = str(row.get("title") or "Kodi Favourite")
        thumbnail = row.get("thumbnail", "")
        item = xbmcgui.ListItem(label=title)
        item.setInfo("video", {"title": title, "mediatype": "video"})
        if thumbnail:
            item.setArt({"thumb": thumbnail, "icon": thumbnail, "poster": thumbnail})
        item.setProperty("KodiHome.KodiFavouriteType", str(row.get("type", "")))
        # Arctic Fuse uses this marker to refresh the widget and return it to
        # its first item only after focus has left the row and later returns.
        item.setProperty("KodiHome.ResetOnLeave", "true")
        item.addContextMenuItems(_context([
            ("Open Kodi Favourites", "ActivateWindow(Favourites)"),
        ]))
        xbmcplugin.addDirectoryItem(
            HANDLE,
            _url(action="run_kodi_favourite", index=index),
            item,
            isFolder=False,
        )
    _finish()


def _refresh_kodi_favourites_widget(params):
    """Refresh a focused Favourites widget once after its row was left."""
    control = str(params.get("control") or "").strip()
    if not re.fullmatch(r"\d{1,6}", control):
        return

    home = xbmcgui.Window(10000)
    reset_key = "KodiHome.WidgetReset.%s" % control
    if home.getProperty(reset_key) != "true":
        return

    # Clear the one-shot flag before changing focus. Container.Update rebuilds
    # the widget and can fire its focus handlers again while Kodi is updating.
    home.clearProperty(reset_key)
    home.setProperty("KodiHome.FavouritesRefreshing", "true")
    try:
        xbmc.executebuiltin("SetFocus(%s,0,absolute)" % control, wait=True)
        if not xbmc.getCondVisibility("Control.HasFocus(%s)" % control):
            raise RuntimeError("Kodi did not restore Favourites widget focus")
        xbmc.executebuiltin(
            "Container.Update(%s,replace)" % _url(action="kodi_favourites"),
            wait=True,
        )
        xbmc.executebuiltin("SetFocus(%s,0,absolute)" % control, wait=True)
    except Exception as exc:
        xbmc.log("Kodi Home: Favourites widget refresh failed: %s" % exc, xbmc.LOGWARNING)
    finally:
        home.clearProperty("KodiHome.FavouritesRefreshing")


def _run_kodi_favourite(params):
    try:
        rows = _rpc(
            "Favourites.GetFavourites",
            {
                "properties": ["path", "window", "windowparameter", "thumbnail"],
            },
        ).get("favourites", [])
        index = int(params.get("index", -1))
        if index < 0 or index >= len(rows):
            _notify("Kodi Favourite not found")
            _finish()
            return
        favourite = rows[index]
        kind = favourite.get("type")
        path = str(favourite.get("path") or "")
        # Kodi's own favourites file preserves the original builtin, including folder return semantics.
        command = ""
        try:
            import xml.etree.ElementTree as ET
            filename = xbmcvfs.translatePath("special://profile/favourites.xml")
            root = ET.parse(filename).getroot()
            matches = [node for node in root.findall("favourite")
                       if node.get("name") == favourite.get("title")]
            if len(matches) == 1:
                candidate = (matches[0].text or "").strip()
                if re.match(r"^(ActivateWindow|RunAddon|RunPlugin|RunScript|PlayMedia|StartAndroidActivity)\(", candidate, re.I):
                    command = candidate
        except (OSError, ET.ParseError):
            pass
        if command:
            pass
        elif kind == "window":
            window = str(favourite.get("window") or "")
            parameter = str(favourite.get("windowparameter") or "")
            if not window:
                _notify("This favourite has no Kodi window")
                _finish()
                return
            command = "ActivateWindow(%s,%s)" % (window, parameter) if parameter else "ActivateWindow(%s)" % window
        elif kind == "media" and path:
            command = 'PlayMedia("%s")' % path.replace('"', "")
        elif kind == "script" and path:
            command = 'RunScript("%s")' % path.replace('"', "")
        elif kind in ("androidapp", "android") and path:
            command = 'StartAndroidActivity("%s")' % path.replace('"', "")
        elif kind in ("unknown", "command") and path and re.match(r"^(ActivateWindow|RunAddon|RunPlugin|RunScript|PlayMedia|StartAndroidActivity)\(", path, re.I):
            command = path
        else:
            _notify("This Kodi Favourite type isn't supported yet: %s" % kind)
            _finish()
            return
        xbmc.executebuiltin(command, wait=True)
    except Exception as exc:
        xbmc.log("Kodi Home: could not open Kodi favourite: %s" % exc, xbmc.LOGERROR)
        _notify("Couldn't open that Kodi Favourite")
    _finish()


def _umbrella_filter_config_path():
    profile = xbmcvfs.translatePath(ADDON.getAddonInfo("profile"))
    xbmcvfs.mkdirs(profile)
    return os.path.join(profile, "umbrella-network-widget.json")


def _umbrella_folder_title(path):
    try:
        value = parse_qs(urlparse(path).query).get("folderName", [""])[0].strip()
        if value:
            return value
    except Exception:
        pass
    value = urlparse(path).path.rstrip("/").rsplit("/", 1)[-1]
    return value or "Umbrella folder"


def _umbrella_network_id_from_path(path):
    try:
        if not APP_FEED_PATH_RE.fullmatch(str(path or "").strip()):
            return ""
        if "plugin.video.umbrella" not in str(path).lower():
            return ""
        outer = parse_qs(urlparse(str(path)).query)
        if outer.get("action", [""])[0] != "tmdbTvshows":
            return ""
        tmdb_url = outer.get("url", [""])[0]
        network_id = parse_qs(urlparse(tmdb_url).query).get("with_networks", [""])[0]
        return network_id if str(network_id).isdigit() else ""
    except Exception:
        return ""


def _umbrella_valid_folder(path):
    return bool(_umbrella_network_id_from_path(path))


def _umbrella_normalize_entries(entries):
    result = []
    seen = set()
    for entry in entries if isinstance(entries, list) else []:
        if isinstance(entry, str):
            path, title = entry, ""
        elif isinstance(entry, dict):
            path = str(entry.get("path") or entry.get("file") or "").strip()
            title = str(entry.get("title") or entry.get("label") or "").strip()
        else:
            continue
        if not _umbrella_valid_folder(path) or path in seen:
            continue
        seen.add(path)
        result.append({"path": path, "title": title or _umbrella_folder_title(path)})
    return result


def _umbrella_filter_config():
    path = _umbrella_filter_config_path()
    data = {}
    try:
        handle = xbmcvfs.File(path)
        raw = handle.read()
        handle.close()
        data = json.loads(raw) if raw else {}
    except Exception as exc:
        xbmc.log("Kodi Home: unable to read Umbrella widget filter: %s" % exc, xbmc.LOGWARNING)
    if not isinstance(data, dict):
        data = {}
    # Import any older saved selection into the new visible/hidden model.
    visible_source = data.get("visible")
    if not isinstance(visible_source, list):
        visible_source = data.get("folders", [])
    return {
        "visible": _umbrella_normalize_entries(visible_source),
        "hidden": _umbrella_normalize_entries(data.get("hidden", [])),
    }


def _save_umbrella_filter_config(config):
    path = _umbrella_filter_config_path()
    handle = xbmcvfs.File(path, "w")
    handle.write(json.dumps(config, ensure_ascii=False, indent=2))
    handle.close()


def _umbrella_widget_configure():
    _folder("Choose Umbrella networks", _url(action="umbrella_browse_add"))
    _folder("Visible networks", _url(action="umbrella_folder_list", state="visible"))
    _folder("Hidden networks", _url(action="umbrella_folder_list", state="hidden"))
    _folder("Add Umbrella Networks to Kodi Favourites", _url(action="umbrella_add_favourite", path=_url(action="umbrella_folder_widget"), title="Umbrella Networks"))
    _folder("Open Umbrella Networks widget", _url(action="umbrella_folder_widget"))
    _folder("Set Umbrella items per page", _url(action="umbrella_page_limit"))
    _folder("Open Umbrella settings", _url(action="umbrella_settings"))
    _finish()


def _add_umbrella_favourite(params):
    """Add a titled Umbrella widget or network shortcut to Kodi's Favourites."""
    path = str(params.get("path") or _url(action="umbrella_folder_widget")).strip()
    if not (path.startswith("plugin://plugin.video.kodihome/") or
            path.startswith("plugin://plugin.video.umbrella/")):
        _notify("Invalid Umbrella favourite path")
        _finish()
        return
    default_title = str(params.get("title") or "Umbrella Networks")
    title = xbmcgui.Dialog().input(
        "Kodi Favourite title",
        default_title,
        type=xbmcgui.INPUT_ALPHANUM,
    ).strip()
    if not title:
        _finish()
        return
    try:
        _rpc("Favourites.AddFavourite", {
            "title": title,
            "type": "media",
            "path": path,
        })
        _notify("Added %s to Kodi Favourites" % title)
    except Exception as exc:
        xbmc.log("Kodi Home: could not add favourite: %s" % exc, xbmc.LOGERROR)
        _notify("Couldn't add that Kodi Favourite")
    _finish()


def _set_umbrella_page_limit():
    if not xbmc.getCondVisibility("System.HasAddon(plugin.video.umbrella)"):
        _notify("Umbrella is not installed")
        _finish()
        return
    umbrella = xbmcaddon.Addon("plugin.video.umbrella")
    options = [10, 20, 30, 40, 50, 60]
    current = int(umbrella.getSetting("page.item.limit") or 20)
    selected_index = xbmcgui.Dialog().select(
        "Umbrella items per page (current: %s)" % current,
        [str(value) for value in options],
        preselect=options.index(current) if current in options else 1,
    )
    if selected_index < 0:
        _finish()
        return
    value = options[selected_index]
    umbrella.setSetting("page.item.limit", str(value))
    _notify("Umbrella page limit set to %s" % value)
    _finish()


def _open_umbrella_settings():
    if not xbmc.getCondVisibility("System.HasAddon(plugin.video.umbrella)"):
        _notify("Umbrella is not installed")
        _finish()
        return
    xbmc.executebuiltin("Addon.OpenSettings(plugin.video.umbrella)", wait=True)
    _finish()


def _umbrella_network_catalog():
    """Read Umbrella's installed network list without opening its Networks folder."""
    if not xbmc.getCondVisibility("System.HasAddon(plugin.video.umbrella)"):
        return []
    try:
        root = xbmcaddon.Addon("plugin.video.umbrella").getAddonInfo("path")
        source_file = os.path.join(root, "resources", "lib", "indexers", "tmdb.py")
        handle = xbmcvfs.File(source_file)
        source = handle.read()
        handle.close()
        tree = ast.parse(source)
        function = next(node for node in ast.walk(tree)
                        if isinstance(node, ast.FunctionDef) and node.name == "get_networks")
        values = next(node.value for node in function.body
                      if isinstance(node, ast.Return) and isinstance(node.value, ast.List))
        result, seen = [], set()
        for row in values.elts:
            if not isinstance(row, (ast.Tuple, ast.List)) or len(row.elts) < 2:
                continue
            name = ast.literal_eval(row.elts[0])
            network_id = str(ast.literal_eval(row.elts[1]))
            if name and network_id.isdigit() and network_id not in seen:
                seen.add(network_id)
                result.append({"title": str(name), "network_id": network_id})
        return result
    except Exception as exc:
        xbmc.log("Kodi Home: could not read Umbrella network list: %s" % exc, xbmc.LOGERROR)
        return []


def _umbrella_network_target(title, network_id):
    sort_fields = {0: "popularity", 1: "title", 2: "vote_average", 3: "vote_count",
                   4: "primary_release_date", 5: "primary_release_date", 6: "primary_release_date"}
    try:
        umbrella = xbmcaddon.Addon("plugin.video.umbrella")
        sort_type = int(umbrella.getSetting("sort.shows.type") or "0")
        sort_order = int(umbrella.getSetting("sort.shows.order") or "0")
    except Exception:
        sort_type, sort_order = 0, 1
    sort_by = sort_fields.get(sort_type, "popularity")
    sort_by += ".desc" if sort_type == 0 or sort_order else ".asc"
    tmdb_url = ("https://api.themoviedb.org/3/discover/tv?api_key=%s"
                "&with_networks=%s&sort_by=%s&page=1") % ("%s", network_id, sort_by)
    if sort_type == 2:
        tmdb_url += "&vote_count.gte=500"
    return "plugin://plugin.video.umbrella/?" + urlencode({
        "action": "tmdbTvshows", "url": tmdb_url, "folderName": title
    })


def _umbrella_browse_add_folder():
    """Present a safe network chooser instead of traversing Umbrella's crash-prone folder."""
    networks = _umbrella_network_catalog()
    if not networks:
        _notify("Couldn't read Umbrella's network list")
        _finish()
        return
    config = _umbrella_filter_config()
    selected = { _umbrella_network_id_from_path(row["path"])
                 for row in config["visible"] + config["hidden"] }
    for network in networks:
        if network["network_id"] not in selected:
            _folder(network["title"], _url(action="umbrella_add_network",
                                           network_id=network["network_id"]))
    _finish()


def _umbrella_add_network(params):
    network_id = str(params.get("network_id") or "")
    network = next((row for row in _umbrella_network_catalog()
                    if row["network_id"] == network_id), None)
    if not network:
        _notify("Umbrella network not found")
        _finish()
        return
    config = _umbrella_filter_config()
    path = _umbrella_network_target(network["title"], network_id)
    config["hidden"] = [
        row for row in config["hidden"]
        if _umbrella_network_id_from_path(row["path"]) != network_id
    ]
    if not any(_umbrella_network_id_from_path(row["path"]) == network_id
               for row in config["visible"]):
        config["visible"].append({"path": path, "title": network["title"]})
    _save_umbrella_filter_config(config)
    _notify("%s added to network widget" % network["title"])
    xbmc.executebuiltin("Container.Refresh")
    _finish()


def _umbrella_folder_list(state="visible"):
    config = _umbrella_filter_config()
    is_hidden = state == "hidden"
    entries = config["hidden" if is_hidden else "visible"]
    if not entries:
        _notify("No %s Umbrella networks" % ("hidden" if is_hidden else "visible"))
        _finish()
        return
    for entry in entries:
        path = entry["path"]
        action = "umbrella_show_folder" if is_hidden else "umbrella_hide_folder"
        label = entry["title"]
        _video_item(
            label,
            path,
            {"title": label, "mediatype": "tvshow"},
            context=[
                ("Show network" if is_hidden else "Hide network",
                 _url(action=action, path=path)),
                *([] if is_hidden else [("Add to Kodi Favourites", _url(
                    action="umbrella_add_favourite", path=path, title=label
                ))]),
            ],
            folder=True,
        )
    _finish()


def _umbrella_folder_widget():
    config = _umbrella_filter_config()
    for entry in config["visible"]:
        path = entry["path"]
        label = entry["title"]
        _video_item(
            label,
            path,
            {"title": label, "mediatype": "tvshow"},
            context=[
                ("Hide network", _url(action="umbrella_hide_folder", path=path)),
                ("Add to Kodi Favourites", _url(
                    action="umbrella_add_favourite", path=path, title=label
                )),
            ],
            folder=True,
        )
    _folder("Manage Umbrella networks", _url(action="umbrella_widget_configure"))
    _finish()


def _umbrella_open_blocked(params):
    title = str(params.get("title") or "Umbrella folder")
    _notify("%s is saved, but opening it is paused to prevent another Kodi crash" % title)
    _finish()


def _umbrella_toggle_folder(params, show=False):
    path = str(params.get("path") or "").strip()
    if not _umbrella_valid_folder(path):
        _notify("Invalid Umbrella folder")
        _finish()
        return
    config = _umbrella_filter_config()
    source_key, target_key = ("hidden", "visible") if show else ("visible", "hidden")
    source = config[source_key]
    target = config[target_key]
    entry = next((row for row in source if row["path"] == path), None)
    if entry:
        source[:] = [row for row in source if row["path"] != path]
    else:
        entry = next((row for row in target if row["path"] == path), None)
    if entry and not any(row["path"] == path for row in target):
        target.append(entry)
    _save_umbrella_filter_config(config)
    _notify("Umbrella network shown" if show else "Umbrella network hidden")
    xbmc.executebuiltin("Container.Refresh")
    _finish()


def _default_app_feed(app):
    """Return the matching Umbrella network feed for a streaming app."""
    title_key = re.sub(r"[^a-z0-9]+", "", str(app.get("title") or "").casefold())
    package_name = str(app.get("package_name") or "")
    if package_name == "com.google.android.youtube.tv":
        title_key = "youtube"

    aliases = {
        "appletv": ("Apple TV+",),
        "appletvplus": ("Apple TV+",),
        "bbciplayer": ("BBC One",),
        "iplayer": ("BBC One",),
        "iplayerwww": ("BBC One",),
        "channel4": ("Channel 4",),
        "all4": ("Channel 4",),
        "disneyplus": ("Disney+",),
        "hbomax": ("HBO Max", "HBO"),
        "max": ("HBO Max", "HBO"),
        "itvx": ("ITV",),
        "netflix": ("Netflix",),
        "paramount": ("Paramount+",),
        "paramountplus": ("Paramount+",),
        "primevideo": ("Amazon",),
        "amazonprimevideo": ("Amazon",),
        "youtube": ("YouTube Premium",),
    }
    wanted = aliases.get(title_key, ())
    if wanted and xbmc.getCondVisibility("System.HasAddon(plugin.video.umbrella)"):
        networks = _umbrella_network_catalog()
        by_name = {
            re.sub(r"[^a-z0-9]+", "", network["title"].casefold()): network
            for network in networks
        }
        for name in wanted:
            match = by_name.get(re.sub(r"[^a-z0-9]+", "", name.casefold()))
            if match:
                return _umbrella_network_target(match["title"], match["network_id"])

    # Retain usable built-in feeds if Umbrella is unavailable or lacks a match.
    if title_key == "youtube":
        return YOUTUBE_PUBLIC_FEED_PATH
    if title_key in ("bbciplayer", "iplayer", "iplayerwww") and xbmc.getCondVisibility(
        "System.HasAddon(plugin.video.iplayerwww)"
    ):
        return BBC_IPLAYER_POPULAR_FEED_PATH
    return ""


def _url(**params):
    return PLUGIN_URL + "?" + urlencode(params)


def _rpc(method, params):
    request = {
        "jsonrpc": "2.0",
        "id": "kodihome-ui",
        "method": method,
        "params": params,
    }
    response = json.loads(xbmc.executeJSONRPC(json.dumps(request)))
    if "error" in response:
        raise RuntimeError(response["error"])
    return response.get("result", {})


def _art(value):
    if not isinstance(value, dict):
        return {}
    return {
        key: value[key]
        for key in ("icon", "thumb", "poster", "fanart", "landscape", "clearlogo", "discart")
        if value.get(key)
    }


def _context(commands):
    return [(label, "RunPlugin(%s)" % target) for label, target in commands]


def _folder(label, target, art=None):
    item = xbmcgui.ListItem(label=label)
    item.setArt(_art(art))
    xbmcplugin.addDirectoryItem(HANDLE, target, item, isFolder=True)


_SERIES_COUNT_SNAPSHOT = None


def _cached_series_count(title):
    global _SERIES_COUNT_SNAPSHOT
    if _SERIES_COUNT_SNAPSHOT is None:
        _SERIES_COUNT_SNAPSHOT = STORE.list_series_episode_counts()
    return _SERIES_COUNT_SNAPSHOT.get(_normalise_identity(title))


def _video_item(label, target, info, art=None, context=None, folder=False, properties=None, resume=None, imdb_rating=None):
    item = xbmcgui.ListItem(label=label)
    info = dict(info)
    # Kodi 22 rejects the old setInfo key `showtitle` and logs one error for
    # every widget item. Normalise it centrally so cached Umbrella and Skin
    # Variables rows do not create hundreds of errors while navigating Home.
    show_title = info.pop("showtitle", None)
    if show_title and not info.get("tvshowtitle"):
        info["tvshowtitle"] = show_title
    runtime = info.pop("runtime", None)
    if runtime and not info.get("duration"):
        info["duration"] = runtime
    local = _matching_local_resume(info)
    if local and local.get("watched"):
        info["playcount"] = max(1, int(info.get("playcount") or 0))
    elif local:
        info["playcount"] = 0
    item.setInfo("video", info)
    # Keep Kodi's original ISO metadata for sorting and filtering.
    # Supply a separate, locale-independent English display label.
    from datetime import date
    properties = dict(properties or {})
    if info.get("mediatype") == "tvshow" and not properties.get("KodiHome.HistoryRemaining"):
        remaining = _cached_series_count(info.get("title") or label)
        if remaining is not None:
            properties["KodiHome.HistoryRemaining"] = str(remaining)
    if resume is None and local and not local.get("watched"):
        resume = local
    if resume:
        position = float(resume.get("position") or 0)
        total = float(resume.get("total") or 0)
        percent = int(min(100, max(0, round(position * 100 / total)))) if total else 0
        properties.setdefault("KodiHome.LocalProgress", "true")
        properties.setdefault("KodiHome.ProgressPercent", str(percent))
        # Arctic Fuse's native circular indicator also reads WatchedProgress.
        # Supplying it explicitly keeps progress visible on TV-show folders,
        # where Kodi does not reliably expose ListItem.PercentPlayed.
        properties.setdefault("WatchedProgress", str(percent))
    if not properties.get("KodiHome.PremiereUK"):
        raw_date = info.get("premiered") or info.get("firstaired")
        if raw_date:
            try:
                parsed = date.fromisoformat(str(raw_date))
                months = ("Jan", "Feb", "Mar", "Apr", "May", "Jun",
                          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
                properties["KodiHome.PremiereUK"] = "%02d %s %04d" % (
                    parsed.day, months[parsed.month - 1], parsed.year)
            except (ValueError, TypeError):
                pass
    if imdb_rating is not None:
        item.getVideoInfoTag().setRating(float(imdb_rating), 0, "imdb", False)
    item.setArt(_art(art))
    if resume:
        try:
            item.getVideoInfoTag().setResumePoint(
                float(resume.get("position") or 0),
                float(resume.get("total") or 0),
            )
        except Exception as exc:
            xbmc.log("Kodi Home: could not set item resume point: %s" % exc, xbmc.LOGDEBUG)
    for key, value in (properties or {}).items():
        item.setProperty(key, str(value))
    if not folder:
        item.setProperty("IsPlayable", "true")
    if context:
        item.addContextMenuItems(_context(context))
    xbmcplugin.addDirectoryItem(HANDLE, target, item, isFolder=folder)


def _normalise_identity(value):
    return " ".join(str(value or "").strip().casefold().split())


def _local_progress_index():
    """Build stable O(1) playback lookups once for the current directory."""
    global _LOCAL_PROGRESS_CACHE, _LOCAL_PROGRESS_INDEX
    if _LOCAL_PROGRESS_INDEX is not None:
        return _LOCAL_PROGRESS_INDEX
    if _LOCAL_PROGRESS_CACHE is None:
        _LOCAL_PROGRESS_CACHE = STORE.list_widget_playback()
    index = {}
    for row in _LOCAL_PROGRESS_CACHE:
        item_key = str(row.get("item_key") or "")
        if item_key:
            index.setdefault(("item-key", item_key), row)
        kind = str(row.get("media_type") or "").lower()
        db_id = int(row.get("kodi_db_id") or 0)
        if db_id:
            index.setdefault(("dbid", kind, db_id), row)
        if kind == "episode":
            show = _normalise_identity(row.get("show_title"))
            if show:
                index.setdefault(("episode", show, int(row.get("season") or 0),
                                  int(row.get("episode") or 0)), row)
                if row.get("state") == "in_progress":
                    index.setdefault(("tvshow", show), row)
        elif kind == "movie":
            title = _normalise_identity(row.get("title"))
            if title:
                index.setdefault(("movie", title, int(row.get("year") or 0)), row)
                index.setdefault(("movie-title", title), row)
    _LOCAL_PROGRESS_INDEX = index
    return index


def _matching_local_row(info):
    """Return Kodi Home's durable playback row for one provider item."""
    index = _local_progress_index()
    media_type = str(info.get("mediatype") or "").lower()
    db_id = int(info.get("dbid") or 0)
    identity = {
        "media_type": media_type,
        "kodi_db_id": db_id,
        "title": info.get("title"),
        "show_title": info.get("tvshowtitle") or info.get("showtitle"),
        "year": info.get("year"),
        "season": info.get("season"),
        "episode": info.get("episode"),
        "uniqueid": info.get("uniqueid") or {},
    }
    exact_key = stable_item_key(identity)
    row = index.get(("item-key", exact_key)) if exact_key else None
    if row is None and db_id:
        row = index.get(("dbid", media_type, db_id))
    if row is None and media_type == "tvshow":
        row = index.get(("tvshow", _normalise_identity(info.get("title"))))
    elif row is None and media_type == "episode":
        row = index.get((
            "episode",
            _normalise_identity(info.get("tvshowtitle") or info.get("showtitle")),
            int(info.get("season") or 0),
            int(info.get("episode") or 0),
        ))
    elif row is None and media_type == "movie":
        title = _normalise_identity(info.get("title"))
        year = int(info.get("year") or 0)
        row = index.get(("movie", title, year)) or index.get(("movie-title", title))
    return row


def _matching_local_resume(info):
    """Apply the local resume point to matching items in every Kodi Home widget."""
    row = _matching_local_row(info)
    if row is None:
        return None
    return {"position": row.get("position_seconds"),
            "total": row.get("duration_seconds"),
            "watched": row.get("state") == "completed"}

def _finish(content="videos"):
    xbmcplugin.setContent(HANDLE, content)
    xbmcplugin.addSortMethod(HANDLE, xbmcplugin.SORT_METHOD_UNSORTED)
    xbmcplugin.endOfDirectory(HANDLE, cacheToDisc=False)


def _notify(message):
    xbmcgui.Dialog().notification("Kodi Home", message, time=2500)


def _movie_details(movie_id):
    base = ["title", "year", "premiered", "plot", "genre", "art", "file", "uniqueid"]
    enriched = base + ["rating", "mpaa", "runtime", "studio", "director"]
    try:
        result = _rpc(
            "VideoLibrary.GetMovieDetails",
            {"movieid": int(movie_id), "properties": enriched},
        )
    except Exception:
        result = _rpc(
            "VideoLibrary.GetMovieDetails",
            {"movieid": int(movie_id), "properties": base},
        )
    return result.get("moviedetails")


def _show_details(show_id):
    minimal = ["title", "year", "premiered", "plot", "genre", "art", "uniqueid"]
    base = minimal + ["episode", "watchedepisodes"]
    enriched = base + ["rating", "mpaa", "studio"]
    try:
        result = _rpc(
            "VideoLibrary.GetTVShowDetails",
            {"tvshowid": int(show_id), "properties": enriched},
        )
    except Exception:
        try:
            result = _rpc(
                "VideoLibrary.GetTVShowDetails",
                {"tvshowid": int(show_id), "properties": base},
            )
        except Exception:
            result = _rpc(
                "VideoLibrary.GetTVShowDetails",
                {"tvshowid": int(show_id), "properties": minimal},
            )
    return result.get("tvshowdetails")


def _episode_details(episode_id):
    # Kodi does not expose "year" as an episode detail property. Asking for it
    # rejects the complete JSON-RPC request on some Kodi versions.
    base = [
        "title", "showtitle", "season", "episode", "plot", "art", "file",
        "playcount", "tvshowid",
    ]
    enriched = base + ["rating", "firstaired", "runtime"]
    try:
        result = _rpc(
            "VideoLibrary.GetEpisodeDetails",
            {"episodeid": int(episode_id), "properties": enriched},
        )
    except Exception:
        result = _rpc(
            "VideoLibrary.GetEpisodeDetails",
            {"episodeid": int(episode_id), "properties": base},
        )
    return result.get("episodedetails")


def _library_episodes(show_id):
    result = _rpc(
        "VideoLibrary.GetEpisodes",
        {
            "tvshowid": int(show_id),
            "properties": [
                "episodeid", "title", "showtitle", "season", "episode",
                "playcount", "art", "file", "plot",
            ],
            "limits": {"start": 0, "end": 500},
            "sort": {"method": "episode", "order": "ascending"},
        },
    )
    episodes = result.get("episodes", [])
    return sorted(
        episodes,
        key=lambda entry: (
            int(entry.get("season") or 0),
            int(entry.get("episode") or 0),
        ),
    )


def _details_for_item(media_type, db_id):
    if media_type == "movie":
        return _movie_details(db_id)
    if media_type == "episode":
        return _episode_details(db_id)
    return None


def _play(path, info, art=None, start_seconds=0):
    if not path:
        _notify("This item has no playable Kodi library path")
        if HANDLE >= 0:
            xbmcplugin.setResolvedUrl(HANDLE, False, xbmcgui.ListItem())
        return

    item = xbmcgui.ListItem(label=info.get("title", ""), path=path)
    info = dict(info)
    runtime = info.pop("runtime", None)
    if runtime and not info.get("duration"):
        info["duration"] = runtime
    item.setInfo("video", info)
    item.setArt(_art(art))
    item.setProperty("IsPlayable", "true")
    if int(start_seconds or 0) > 0:
        # Kodi's ListItem StartOffset property is expressed in seconds.
        item.setProperty("StartOffset", str(int(start_seconds)))

    # The service reads this canonical route before a resolver replaces it
    # with a temporary stream URL. It contains no credentials or stream links.
    xbmcgui.Window(10000).setProperty("KodiHome.PlaybackSource", json.dumps({
        "path": path, "expires": time.time() + 60,
    }))

    if HANDLE >= 0:
        xbmcplugin.setResolvedUrl(HANDLE, True, item)
    else:
        xbmc.Player().play(path, item)


def _play_library(media_type, db_id, start_seconds=0):
    details = _details_for_item(media_type, db_id)
    if not details:
        _notify("Kodi could not find this library item")
        if HANDLE >= 0:
            xbmcplugin.setResolvedUrl(HANDLE, False, xbmcgui.ListItem())
        return
    info = {
        "title": details.get("title", ""),
        "mediatype": media_type,
        "dbid": int(db_id),
        "year": details.get("year", 0),
        "plot": details.get("plot", ""),
        "genre": details.get("genre", []),
    }
    if media_type == "episode":
        info.update(
            {
                "tvshowtitle": details.get("showtitle", ""),
                "season": details.get("season", 0),
                "episode": details.get("episode", 0),
            }
        )
    _play(details.get("file", ""), info, details.get("art"), start_seconds)


ANDROID_APPS_PATH = "androidapp://sources/apps/"
ANDROID_APPS_PREFIX = ANDROID_APPS_PATH
ANDROID_PACKAGE_RE = re.compile(r"^[A-Za-z0-9._]+$")


APP_BRAND_PACKAGES = {
    "com.netflix.ninja": "netflix",
    "com.disney.disneyplus": "disneyplus",
    "com.amazon.amazonvideo.livingroom": "primevideo",
    "com.google.android.youtube.tv": "youtube",
    "com.google.android.youtube.tvkids": "youtubekids",
    "com.apple.atve.androidtv.appletv": "appletv",
    "com.bbc.iplayer": "bbciplayer",
    "air.ITVMobilePlayer": "itvx",
    "com.itv.itvx": "itvx",
    "com.channel4.android": "channel4",
    "com.paramountplus": "paramountplus",
    "com.stremio.one": "stremio",
    "com.android.vending": "googleplaystore",
    "com.nvidia.geforcenow": "geforcenow"
}

APP_CLEARLOGO_FILES = {
    "xbox": "xbox.png",
    "xboxcloudgaming": "xbox.png",
    "xboxgamepass": "xbox.png",
    "stremio": "stremio.svg",
    "googleplaystore": "google-play-store.svg",
    "playstore": "google-play-store.svg",
    "geforcenow": "geforce-now.svg",
    "nvidiageforcenow": "geforce-now.svg",
    "netflix": "netflix.png",
    "disneyplus": "disney-plus.png",
    "disney": "disney-plus.png",
    "primevideo": "prime-video.png",
    "amazonprimevideo": "prime-video.png",
    "appletv": "apple-tv.png",
    "appletvplus": "apple-tv.png",
    "bbciplayer": "bbc-iplayer.png",
    "itvx": "itvx.png",
    "youtube": "youtube.png",
    "youtubekids": "youtube.png",
    "hbomax": "hbo-max.png",
    "max": "hbo-max.png",
    "channel4": "channel-4.png",
    "all4": "channel-4.png",
    "now": "now.png",
    "paramountplus": "paramount-plus.png",
    "paramount": "paramount-plus.png",
}


def _default_app_clearlogo(app):
    """Return the approved brand-colour mark for a known launcher app."""
    title = str(app.get("title") or "").casefold()
    key = re.sub(r"[^a-z0-9]+", "", title)
    key = APP_BRAND_PACKAGES.get(app.get("package_name"), key)
    filename = APP_CLEARLOGO_FILES.get(key)
    if not filename:
        return ""

    addon_path = xbmcvfs.translatePath(ADDON.getAddonInfo("path"))
    normalized = os.path.join(addon_path, "resources", "app-logos", "normalized-v7", os.path.splitext(filename)[0] + ".png")
    if xbmcvfs.exists(normalized):
        return normalized

    # Retain the last approved white artwork as a safe upgrade fallback.
    normalized = os.path.join(addon_path, "resources", "app-logos", "normalized-v6", os.path.splitext(filename)[0] + ".png")
    if xbmcvfs.exists(normalized):
        return normalized

    if key in ("paramount", "paramountplus"):
        profile = xbmcvfs.translatePath(ADDON.getAddonInfo("profile"))
        path = os.path.join(profile, "app-brand-logos", "paramount-plus-mark.png")
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if not os.path.isfile(path):
                with open(path, "wb") as handle:
                    handle.write(base64.b64decode(PARAMOUNT_PLUS_MARK_B64))
            if xbmcvfs.exists(path):
                return path
        except Exception as exc:
            xbmc.log("Kodi Home: could not create Paramount+ logo mark: %s" % exc, xbmc.LOGDEBUG)

    addon_path = xbmcvfs.translatePath(ADDON.getAddonInfo("path"))
    path = os.path.join(addon_path, "resources", "app-logos", filename)
    return path if xbmcvfs.exists(path) else ""


def _app_clearlogo(app):
    """Use valid custom artwork except for a stale Paramount+ bundled-logo path."""
    custom_path = str(app.get("clearlogo_path") or "").strip()
    title_key = re.sub(r"[^a-z0-9]+", "", str(app.get("title") or "").casefold())
    if custom_path:
        bundled = custom_path.replace("\\", "/").lower()
        if "/resources/app-logos/" in bundled or bundled.startswith("special://home/addons/plugin.video.kodihome/resources/app-logos/"):
            return _default_app_clearlogo(app)
        is_paramount = title_key in ("paramount", "paramountplus")
        if custom_path.startswith(("http://", "https://", "image://")):
            return custom_path
        else:
            translated = xbmcvfs.translatePath(custom_path)
            if xbmcvfs.exists(translated):
                basename = os.path.basename(translated).casefold()
                if not is_paramount or basename not in ("paramount-plus.png", "paramount-plus-v2.png", "paramount-plus-mark.png"):
                    return translated
    return _default_app_clearlogo(app)


def _app_art(app, fallback_fanart=""):
    icon = app.get("icon_path") or ""
    return _art({
        "icon": icon,
        "thumb": icon,
        "poster": icon,
        "clearlogo": _app_clearlogo(app),
        "fanart": app.get("fanart_path") or fallback_fanart,
    })


def _app_folder(label, target, context=None):
    item = xbmcgui.ListItem(label=label)
    if context:
        item.addContextMenuItems(_context(context))
    xbmcplugin.addDirectoryItem(HANDLE, target, item, isFolder=True)


def _app_groups():
    groups = STORE.list_app_groups()
    _folder("Create app group", _url(action="app_create_group"))
    _folder("Add installed app", _url(action="app_choose_group"))
    for group in groups:
        group_id = group["group_id"]
        label = "%s (%d)" % (group["name"], group["app_count"])
        context = [
            ("Rename group", _url(action="app_rename_group", group_id=group_id)),
            ("Choose networks shown", _url(action="app_filter_group", group_id=group_id)),
        ]
        if STORE.get_app_group_display_filter(group_id) is not None:
            context.append(("Show all networks", _url(action="app_clear_group_filter", group_id=group_id)))
        context.append(("Delete group", _url(action="app_delete_group", group_id=group_id)))
        _app_folder(
            label,
            _url(action="app_group", group_id=group_id),
            context,
        )
    _finish()



def _filter_app_group(params):
    group_id = int(params.get("group_id", 0))
    group = STORE.get_app_group(group_id)
    apps = STORE.list_apps(group_id)
    if not group or not apps:
        _notify("No networks are available in this group")
        return

    visible_packages = STORE.get_app_group_display_filter(group_id)
    selected = set(visible_packages) if visible_packages is not None else {
        app["package_name"] for app in apps
    }
    labels = [app.get("title") or app["package_name"] for app in apps]
    preselected = [
        index for index, app in enumerate(apps)
        if app["package_name"] in selected
    ]
    result = xbmcgui.Dialog().multiselect(
        "Networks shown in %s" % group["name"],
        labels,
        preselect=preselected,
        useDetails=False,
    )
    if result is None:
        return
    if not result:
        _notify("Select at least one network")
        return

    STORE.set_app_group_display_filter(
        group_id,
        [apps[index]["package_name"] for index in result],
    )
    _notify("Network widget filter saved")
    xbmc.executebuiltin("Container.Refresh")


def _clear_app_group_filter(params):
    group_id = int(params.get("group_id", 0))
    STORE.clear_app_group_display_filter(group_id)
    _notify("All networks restored")
    xbmc.executebuiltin("Container.Refresh")


def _app_group_route(params):
    group_name = params.get("group_name", "")
    if group_name:
        group = STORE.get_app_group_by_name(group_name)
        _app_group(group["group_id"] if group else 0)
    else:
        _app_group(int(params.get("group_id", 0)))


def _configured_hubs():
    """Read the active profile's Skin Variables hub configuration, without modifying it."""
    skin = xbmc.getSkinDir()
    filename = "skinvariables-shortcut-hubs.json"
    paths = (
        "special://profile/addon_data/script.skinvariables/nodes/%s/%s" % (skin, filename),
        "special://skin/shortcuts/%s" % filename,
        "special://skin/shortcuts/presets/library/%s" % filename,
    )
    xbmc.log("Kodi Home hub discovery: active skin=%s" % skin, xbmc.LOGWARNING)
    discovered = {}
    disabled = set()
    for path in paths:
        xbmc.log("Kodi Home hub discovery: %s exists=%s" % (path, xbmcvfs.exists(path)), xbmc.LOGWARNING)
        if not xbmcvfs.exists(path):
            continue
        try:
            handle = xbmcvfs.File(path)
            try:
                rows = json.loads(handle.read())
            finally:
                handle.close()
            if not isinstance(rows, list):
                raise ValueError("Expected hub list")
            hubs = {}
            for row in rows:
                if not isinstance(row, dict):
                    continue
                window = str(row.get("window", ""))
                if not re.fullmatch(r"11[0-9]{2}", window):
                    continue
                if str(row.get("disabled", "")).lower() in ("true", "1", "yes"):
                    if window not in discovered:
                        disabled.add(window)
                    continue
                if window in disabled or window in discovered:
                    continue
                label = str(row.get("label") or "")
                def localize(match):
                    number = int(match.group(1))
                    return (xbmc.getLocalizedString(number) if number < 31000
                            else xbmcaddon.Addon(skin).getLocalizedString(number)) or match.group(0)
                try:
                    label = re.sub(r"\$LOCALIZE\[(\d+)\]", localize, label)
                except Exception:
                    label = ""
                if not label or label.startswith("$"):
                    label = {"1101": "Movie Library", "1102": "TV Library", "1107": "Live TV"}.get(window, "Hub " + window)
                hubs[window] = (label, "ReplaceWindow(%s)" % window, str(row.get("icon") or ""))
            xbmc.log("Kodi Home hub discovery: enabled=%s disabled=%s" % (sorted(hubs), sorted(disabled)), xbmc.LOGWARNING)
            discovered.update(hubs)
        except Exception as exc:
            xbmc.log("Kodi Home: could not read hub configuration: %s" % exc, xbmc.LOGWARNING)
            continue
    if "arctic.fuse.3" in skin.lower():
        for window, label, icon in (("1101", "Movie Library", "film.png"), ("1102", "TV Library", "tv.png"), ("1107", "Live TV", "livetv.png")):
            discovered.setdefault(window, (label, "ReplaceWindow(%s)" % window, "special://skin/extras/icons/" + icon))
    if discovered or disabled:
        return discovered
    # Default native library hubs remain selectable if Skin Variables is unavailable.
    if "arctic.fuse.3" in skin.lower():
        return {
            "1101": ("Movie Library", "ReplaceWindow(1101)", "special://skin/extras/icons/film.png"),
            "1102": ("TV Library", "ReplaceWindow(1102)", "special://skin/extras/icons/tv.png"),
        }
    return {}



def _migrate_hub_shortcuts(group_id, hubs):
    state = STORE.launcher_state(group_id)
    # Match the configured hub icon, not its slot: users can rearrange hubs.
    for legacy, icon in (("movies", "film.png"), ("tv", "tv.png"),
                         ("pvr", "livetv.png"), ("music", "songs.png")):
        old = "hub:" + legacy
        if old not in state:
            continue
        matches = [key for key, hub in hubs.items()
                   if hub[2].rsplit("/", 1)[-1].lower() == icon]
        if len(matches) == 1:
            STORE.migrate_launcher_shortcut(group_id, old, "hub:" + matches[0])
    return STORE.launcher_state(group_id)


def _queue_launcher_return(group_id, kind):
    xbmc.log("Kodi Home MRU: queue kind=%s group=%s window=%s" % (kind, group_id, xbmcgui.getCurrentWindowId()), xbmc.LOGWARNING)
    if kind == "android":
        xbmcgui.Window(10000).setProperty("KodiHome.LauncherReturn", json.dumps({
            "group": group_id, "control": 0, "window": 10000,
            "kind": kind, "started": time.time()
        }))
        xbmc.log("Kodi Home MRU: queued Android group without focus", xbmc.LOGWARNING)
        return
    for control in range(501, 511):
        if (xbmc.getCondVisibility("Control.HasFocus(%d)" % control)
                and xbmc.getInfoLabel("Container(%d).ListItem.Property(KodiHome.LauncherGroup)" % control) == str(group_id)):
            xbmcgui.Window(10000).setProperty("KodiHome.LauncherReturn", json.dumps({
                "group": group_id, "control": control, "window": xbmcgui.getCurrentWindowId(),
                "kind": kind, "started": time.time()
            }))
            xbmc.log("Kodi Home MRU: queued control=%s" % control, xbmc.LOGWARNING)
            break
    else:
        xbmc.log("Kodi Home MRU: no focused matching widget", xbmc.LOGWARNING)


def _refresh_launcher_group(group_id):
    """Refresh every visible widget for a launcher group after a context edit."""
    group = str(int(group_id or 0))
    if group == "0":
        return
    home = xbmcgui.Window(10000)
    home.setProperty("KodiHome.LauncherDirty." + group, "true")
    revision = str(time.time_ns())
    for control in range(501, 511):
        if xbmc.getInfoLabel("Container(%d).ListItem.Property(KodiHome.LauncherGroup)" % control) == group:
            home.setProperty("KodiHome.LauncherRevision.%d" % control, revision)


def _hub_action(params):
    group_id = int(params.get("group_id", 0))
    if not STORE.get_app_group(group_id):
        return
    action = params.get("action")
    key = params.get("hub", "")
    HUB_SHORTCUTS = _configured_hubs()
    state = _migrate_hub_shortcuts(group_id, HUB_SHORTCUTS)
    if action == "hub_add":
        if not HUB_SHORTCUTS:
            _notify("No configured hubs found; check skin hub settings")
            return
        choices = [k for k in HUB_SHORTCUTS if "hub:" + k not in state]
        if not choices:
            _notify("All available hubs already added")
            return
        index = xbmcgui.Dialog().select("Add hub", [HUB_SHORTCUTS[k][0] for k in choices])
        if index < 0:
            return
        key = choices[index]
        STORE.launcher_state(group_id, "hub:" + key, label=HUB_SHORTCUTS[key][0])
    elif "hub:" + key in state:
        if action == "hub_launch":
            if key not in HUB_SHORTCUTS:
                _notify("Hub is currently unavailable")
                return
            STORE.launcher_state(group_id, "hub:" + key, opened=True)
            xbmcgui.Window(10000).setProperty("KodiHome.LauncherDirty.%s" % group_id, "true")
            _queue_launcher_return(group_id, "hub")
            xbmc.executebuiltin(HUB_SHORTCUTS[key][1])
            return
        if action == "hub_remove":
            STORE.launcher_state(group_id, "hub:" + key, remove=True)
        elif action == "hub_rename":
            label = xbmcgui.Dialog().input("Rename shortcut", state["hub:" + key]["label"])
            if not label:
                return
            STORE.launcher_state(group_id, "hub:" + key, label=label)
    _refresh_launcher_group(group_id)
    xbmc.executebuiltin("Container.Refresh")


def _hub_logo(key, label, hub):
    name = (label + " " + (hub[0] if hub else "")).casefold()
    category = "custom"
    for words, kind in ((("kids", "children", "family"), "kids"), (("network", "service"), "networks"), (("documentary", "documentaries"), "documentaries"), (("live tv", "pvr"), "pvr"), (("movie", "film", "cinema"), "movies"), (("tv", "series", "television"), "tv"), (("music", "listen"), "music"), (("game",), "games"), (("favourite", "favorite"), "favourites")):
        if any(word in name for word in words):
            category = kind
            break
    if category == "custom":
        category = {"1101": "movies", "1102": "tv", "1107": "pvr"}.get(key, "custom")
    path = os.path.join(xbmcvfs.translatePath(ADDON.getAddonInfo("path")), "resources", "app-logos", "normalized-hubs-v8", "hub-entertainment-" + category + ".png")
    return path if xbmcvfs.exists(path) else (hub[2] if hub else "")


def _hub_hero_source(group_id, key, value=None):
    profile = xbmcvfs.translatePath(ADDON.getAddonInfo("profile"))
    filename = os.path.join(profile, "hub-hero-sources.json")
    try:
        with open(filename, encoding="utf-8") as handle:
            sources = json.load(handle)
    except FileNotFoundError:
        sources = {}
    except (ValueError, OSError):
        _notify("Unable to read saved hub hero sources")
        return ""
    identity = "%s:%s" % (group_id, key)
    if value is not None:
        if value:
            sources[identity] = value
        else:
            sources.pop(identity, None)
        os.makedirs(profile, exist_ok=True)
        with open(filename + ".tmp", "w", encoding="utf-8") as handle:
            json.dump(sources, handle)
        os.replace(filename + ".tmp", filename)
    return sources.get(identity, "")


def _edit_hub_hero(params):
    group_id = int(params.get("group_id", 0))
    key = params.get("hub", "")
    if "hub:" + key not in STORE.launcher_state(group_id):
        return
    path = "" if params.get("action") == "hub_clear_hero" else _pick_hero_source()
    if path is None:
        return
    _hub_hero_source(group_id, key, path)
    _refresh_launcher_group(group_id)
    _notify("Hero source saved" if path else "Hero source removed")
    xbmc.executebuiltin("Container.Refresh")


def _hub_tile(group_id, key, label, hubs):
    target = _url(action="hub_launch", group_id=group_id, hub=key)
    item = xbmcgui.ListItem(label=label, path=target)
    item.setInfo("video", {"title": label, "mediatype": "video"})
    item.setProperty("KodiHome.AppTile", "true")
    item.setProperty("KodiHome.LauncherGroup", str(group_id))
    hub = hubs.get(key)
    if not hub:
        item.setLabel(label + " (unavailable)")
    logo = _hub_logo(key, label, hub)
    if logo:
        item.setArt({"clearlogo": logo})
        item.setProperty("KodiHome.HasClearLogo", "true")
    else:
        item.setProperty("KodiHome.HasClearLogo", "false")
    source = _hub_hero_source(group_id, key)
    xbmc.log("Kodi Home hero: hub=%s source_saved=%s" % (key, bool(source)), xbmc.LOGINFO)
    if source:
        feed = _app_spotlight_feed_path({"feed_path": source})
        item.setProperty("app_spotlight_path", feed)
        item.setProperty("app_spotlight_label", label)
        item.setProperty("app_spotlight_reload", "hub:%s:%s:%s" % (group_id, key, source))
        item.setProperty("KodiHome.LiveFeedPath", feed)
        item.setProperty("KodiHome.SpotlightReload", "hub:%s:%s:%s" % (group_id, key, source))
    item.setProperty("KodiHome.SpotlightLogo", logo or "")
    item.setProperty("KodiHome.SpotlightLabel", label)
    item.setProperty("app_spotlight_logo", logo or "")
    item.addContextMenuItems(_context([
        ("Open", target),
            ("Add Android app", _url(action="launcher_add_android", group_id=group_id)),
            ("Add hub", _url(action="hub_add", group_id=group_id)),
        ("Rename shortcut", _url(action="hub_rename", group_id=group_id, hub=key)),
        ("Remove shortcut", _url(action="hub_remove", group_id=group_id, hub=key)),
    ]))
    xbmcplugin.addDirectoryItem(HANDLE, target, item, isFolder=True)


def _app_group(group_id):
    group = STORE.get_app_group(group_id)
    if not group:
        _notify("App group not found")
        _app_groups()
        return

    apps = STORE.list_apps(group["group_id"])
    visible_packages = STORE.get_app_group_display_filter(group["group_id"])
    if visible_packages is not None:
        visible_set = set(visible_packages)
        apps = [app for app in apps if app["package_name"] in visible_set]
    HUB_SHORTCUTS = _configured_hubs()
    state = _migrate_hub_shortcuts(group_id, HUB_SHORTCUTS)
    entries = [("app:" + app["package_name"], app) for app in apps]
    entries.extend((key, row) for key, row in state.items()
                   if key.startswith("hub:"))
    entries.sort(key=lambda entry: state.get(entry[0], {}).get("opened_at", 0), reverse=True)
    xbmc.log("Kodi Home MRU: directory group=%s first=%s" % (group_id, entries[0][0] if entries else "empty"), xbmc.LOGWARNING)
    if not entries:
        _folder("Add hub", _url(action="hub_add", group_id=group_id))
        _folder("Add apps", _url(action="app_picker", group_id=group_id))
    for shortcut, app in entries:
        if shortcut.startswith("hub:"):
            _hub_tile(group_id, shortcut[4:], app["label"], HUB_SHORTCUTS)
            continue
        package_name = app["package_name"]
        if not ANDROID_PACKAGE_RE.fullmatch(package_name):
            continue
        target = _url(action="launch_app", package=package_name, group_id=group_id)
        label = app.get("title") or package_name
        if label == package_name:
            label = _android_app_label(package_name)
        item = xbmcgui.ListItem(label=label, path=target)
        # App tiles use app artwork and explicitly chosen fanart folders only.
        # Automatic library matching made unrelated library titles become the app hero.
        app_art = _app_art(app)
        item.setArt(app_art)
        item.setProperty("KodiHome.AppTile", "true")
        item.setProperty("KodiHome.LauncherGroup", str(group_id))
        item.setProperty(
            "KodiHome.HasClearLogo",
            "true" if app_art.get("clearlogo") else "false",
        )
        background_folder = app.get("fanart_folder_path") or ""
        if background_folder:
            item.setProperty("KodiHome.BackgroundFolder", background_folder)
        # Keep the app's existing feed as a fallback so the hero retains its
        # working backdrop while Kodi's library metadata catches up.
        feed_path = _app_spotlight_feed_path(app)
        reload_key = "%s:%s" % (package_name, feed_path or "no-feed")
        spotlight_label = label
        if feed_path.startswith(PLUGIN_URL) and "action=app_library_feed" in feed_path:
            spotlight_label = "%s Library" % label
        elif package_name == "com.google.android.youtube.tv":
            spotlight_label = "YouTube Trending"
        elif feed_path:
            spotlight_label = "%s Feed" % label
        if feed_path:
            item.setProperty("KodiHome.LiveFeedPath", feed_path)
            # Arctic Fuse reads these item properties to replace its Home hero
            # with the selected app's live add-on feed.
            item.setProperty("app_spotlight_path", feed_path)
            item.setProperty("app_spotlight_label", spotlight_label)
            item.setProperty("app_spotlight_reload", reload_key)
        item.setProperty("KodiHome.SpotlightLogo", app_art.get("clearlogo", ""))
        item.setProperty("KodiHome.SpotlightBackdrop", app_art.get("fanart", ""))
        item.setProperty("KodiHome.SpotlightLabel", label)
        item.setProperty("KodiHome.SpotlightReload", reload_key)
        # Keep the property names expected by Arctic Fuse's app spotlight.
        item.setProperty("app_spotlight_logo", app_art.get("clearlogo", ""))
        item.setProperty("app_spotlight_blur", app_art.get("fanart", ""))
        item.setInfo("video", {
            "title": label,
            "plot": "",
        })
        item.addContextMenuItems(_context([
            ("Open", target),
            ("Add Android app", _url(action="launcher_add_android", group_id=group_id)),
            ("Add hub", _url(action="hub_add", group_id=group_id)),
            ("Rename shortcut", _url(
                action="app_rename",
                package=package_name,
                title=app["title"],
                group_id=group_id,
            )),
            ("Remove shortcut", _url(
                action="app_remove",
                package=package_name,
                group_id=group["group_id"],
            )),
        ]))
        xbmcplugin.addDirectoryItem(HANDLE, target, item, isFolder=False)
    _finish()


def _create_app_group():
    name = xbmcgui.Dialog().input("New app group")
    if name:
        try:
            STORE.add_app_group(name)
            _notify("App group created")
        except Exception as exc:
            xbmc.log("Kodi Home: could not create app group: %s" % exc, xbmc.LOGWARNING)
            _notify("Could not create app group")
    _app_groups()


def _rename_app_group(group_id):
    group = STORE.get_app_group(group_id)
    if group:
        name = xbmcgui.Dialog().input(
            "Rename app group",
            defaultt=group["name"],
        )
        if name:
            try:
                STORE.rename_app_group(group_id, name)
                _notify("App group updated")
            except Exception as exc:
                xbmc.log("Kodi Home: could not rename app group: %s" % exc, xbmc.LOGWARNING)
                _notify("Could not rename app group")
    _app_groups()


def _delete_app_group(group_id):
    group = STORE.get_app_group(group_id)
    if group and xbmcgui.Dialog().yesno(
        "Delete app group",
        "Remove '%s' and its group membership?" % group["name"],
    ):
        STORE.remove_app_group(group_id)
        _notify("App group deleted")
    _app_groups()


def _choose_app_group():
    groups = STORE.list_app_groups()
    if not groups:
        _create_app_group()
        groups = STORE.list_app_groups()
    if not groups:
        _finish()
        return

    selected = xbmcgui.Dialog().select(
        "Choose app group",
        [group["name"] for group in groups],
    )
    if selected >= 0:
        _installed_app_picker(groups[selected]["group_id"])
    else:
        _app_groups()


def _android_app_label(package_name):
    known_apps = {
        "com.netflix.ninja": "Netflix",
        "com.disney.disneyplus": "Disney+",
        "com.amazon.amazonvideo.livingroom": "Prime Video",
        "com.google.android.youtube.tv": "YouTube",
        "com.google.android.youtube.tvkids": "YouTube Kids",
        "com.apple.atve.androidtv.appletv": "Apple TV",
        "com.bbc.iplayer": "BBC iPlayer",
        "air.ITVMobilePlayer": "ITVX",
        "com.itv.itvx": "ITVX",
        "com.channel4.android": "Channel 4",
        "com.paramountplus": "Paramount+",
        "com.stremio.one": "Stremio",
        "com.android.vending": "Google Play Store",
        "com.nvidia.geforcenow": "GeForce NOW",
    }
    if package_name in known_apps:
        return known_apps[package_name]
    parts = [part for part in package_name.split(".") if part not in (
        "com", "org", "net", "android", "tv", "app", "mobile", "client"
    )]
    return " ".join(part[:1].upper() + part[1:] for part in parts) or package_name


def _launcher_add_android(group_id):
    group = STORE.get_app_group(group_id)
    if not group:
        return
    try:
        directories, files = xbmcvfs.listdir(ANDROID_APPS_PATH)
    except Exception:
        _notify("Could not read installed Android apps")
        return
    registered = {app["package_name"] for app in STORE.list_apps(group_id)}
    packages = sorted({str(p).strip("/") for p in directories + files
                       if ANDROID_PACKAGE_RE.fullmatch(str(p).strip("/"))
                       and not str(p).endswith((".png", ".apk"))}
                      - registered, key=lambda p: _android_app_label(p).casefold())
    if not packages:
        _notify("No additional Android apps available")
        return
    selected = xbmcgui.Dialog().select("Add Android app", [_android_app_label(p) for p in packages])
    if selected < 0:
        return
    package = packages[selected]
    STORE.add_app(package, _android_app_label(package), ANDROID_APPS_PREFIX + package + ".png", group_id)
    _refresh_launcher_group(group_id)
    xbmc.executebuiltin("Container.Refresh")


def _launcher_context(target=""):
    target = target or xbmcgui.Window(10000).getProperty("KodiHome.ContextTarget")
    xbmcgui.Window(10000).clearProperty("KodiHome.ContextTarget")
    parsed = urlparse(target)
    if parsed.scheme != "plugin" or parsed.netloc != ADDON_ID:
        return
    params = {k: v[0] for k, v in parse_qs(parsed.query).items()}
    group_id = int(params.get("group_id", 0))
    if not STORE.get_app_group(group_id):
        return
    action = params.get("action")
    commands = [("Open", target),
                ("Add Android app", _url(action="launcher_add_android", group_id=group_id)),
                ("Add hub", _url(action="hub_add", group_id=group_id))]
    if action == "hub_launch":
        key = params.get("hub", "")
        commands += [("Rename shortcut", _url(action="hub_rename", group_id=group_id, hub=key)),
                     ("Remove shortcut", _url(action="hub_remove", group_id=group_id, hub=key))]
    elif action == "launch_app":
        package = params.get("package", "")
        app = next((a for a in STORE.list_apps(group_id) if a["package_name"] == package), None)
        if not app:
            return
        commands += [("Rename shortcut", _url(action="app_rename", package=package, title=app.get("title") or package, group_id=group_id)),
                     ("Remove shortcut", _url(action="app_remove", package=package, group_id=group_id))]
    else:
        return
    title = xbmcgui.Window(10000).getProperty("KodiHome.ContextLabel") or "Shortcut options"
    xbmcgui.Window(10000).clearProperty("KodiHome.ContextLabel")
    commands.append(("Refresh widget", _url(action="refresh_widget")))
    commands.append(("Add to favourites", None))
    selected = xbmcgui.Dialog().select(title, [label for label, url in commands])
    if selected >= 0:
        if commands[selected][1] is None:
            _rpc("Favourites.AddFavourite", {"title": title, "type": "media", "path": target})
        else:
            xbmc.executebuiltin("RunPlugin(%s)" % commands[selected][1])


def _installed_app_picker(group_id):
    group = STORE.get_app_group(group_id)
    if not group:
        _notify("App group not found")
        _app_groups()
        return
    try:
        # Files.GetDirectory is rejected by Kodi's JSON-RPC remote-path
        # security check for androidapp:// URLs. Use Kodi's local VFS API.
        directories, files = xbmcvfs.listdir(ANDROID_APPS_PATH)
        package_names = sorted(set(directories + files), key=str.casefold)
    except Exception as exc:
        xbmc.log("Kodi Home: could not list Android apps: %s" % exc, xbmc.LOGWARNING)
        _notify("Could not read the installed Android apps")
        _app_group(group_id)
        return

    registered = {app["package_name"] for app in STORE.list_apps(group_id)}
    for package_name in package_names:
        package_name = str(package_name).strip("/")
        if not package_name or package_name.endswith((".png", ".apk")):
            continue
        if not ANDROID_PACKAGE_RE.fullmatch(package_name):
            continue

        label = _android_app_label(package_name)
        app_path = ANDROID_APPS_PREFIX + package_name
        icon_path = app_path + ".png"
        added = package_name in registered
        display_label = label + ("  ✓" if added else "")
        item = xbmcgui.ListItem(label=display_label)
        item.setArt({"icon": icon_path, "thumb": icon_path})
        item.setInfo("video", {
            "title": label,
            "mediatype": "video",
            "plot": "Installed Android app",
        })
        target = _url(
            action="app_add",
            group_id=group_id,
            package=package_name,
            label=label,
            icon=icon_path,
        )
        item.addContextMenuItems(_context([
            ("Add to %s" % group["name"], target),
        ]))
        xbmcplugin.addDirectoryItem(HANDLE, target, item, isFolder=True)
    _finish()


def _add_installed_app(params):
    group_id = int(params.get("group_id", 0))
    package_name = params.get("package", "")
    if not ANDROID_PACKAGE_RE.fullmatch(package_name):
        _notify("Invalid Android package name")
        _installed_app_picker(group_id)
        return
    group = STORE.get_app_group(group_id)
    if not group:
        _notify("App group not found")
        _app_groups()
        return
    STORE.add_app(
        package_name,
        params.get("label", package_name),
        params.get("icon", ""),
        group_id,
    )
    xbmcgui.Window(10000).setProperty("KodiHome.LauncherDirty.%s" % group_id, "true")
    _notify("Added to %s" % group["name"])
    _installed_app_picker(group_id)


def _mark_app_groups_dirty(package_name, group_id=None):
    home = xbmcgui.Window(10000)
    for group in STORE.list_app_groups():
        current = group["group_id"]
        if group_id is not None and current != int(group_id):
            continue
        if any(app["package_name"] == package_name for app in STORE.list_apps(current)):
            home.setProperty("KodiHome.LauncherDirty.%s" % current, "true")


def _rename_app(params):
    package_name = params.get("package", "")
    if not ANDROID_PACKAGE_RE.fullmatch(package_name):
        _notify("Invalid Android package name")
        return
    current_title = params.get("title", package_name)
    title = xbmcgui.Dialog().input("Rename app", defaultt=current_title)
    if title:
        _mark_app_groups_dirty(package_name)
        STORE.add_app(package_name, title)
        group_id = int(params.get("group_id", 0))
        if group_id:
            _refresh_launcher_group(group_id)
        _notify("App name updated")
        xbmc.executebuiltin("Container.Refresh")


def _remove_app(params):
    package_name = params.get("package", "")
    group_id = params.get("group_id")
    if not ANDROID_PACKAGE_RE.fullmatch(package_name):
        _notify("Invalid Android package name")
        return
    _mark_app_groups_dirty(package_name, group_id)
    removed = STORE.remove_app(
        package_name,
        int(group_id) if group_id else None,
    )
    if group_id:
        _refresh_launcher_group(int(group_id))
    _notify("App removed" if removed else "App was not in that group")
    xbmc.executebuiltin("Container.Refresh")


def _edit_app_art(params):
    package_name = params.get("package", "")
    field = params.get("field", "")
    if not ANDROID_PACKAGE_RE.fullmatch(package_name):
        _notify("Invalid Android package name")
        return
    if field not in ("clearlogo", "fanart"):
        _notify("Unsupported app artwork type")
        return
    heading = "Choose white app logo" if field == "clearlogo" else "Choose app background"
    selected = xbmcgui.Dialog().browseSingle(
        2,
        heading,
        "files",
        ".png|.jpg|.jpeg|.webp",
        True,
        False,
    )
    if selected:
        STORE.update_app_artwork(package_name, field, selected)
        group_id = int(params.get("group_id", 0))
        if group_id:
            _refresh_launcher_group(group_id)
        _notify("App artwork updated")
        xbmc.executebuiltin("Container.Refresh")


def _browse_app_feed(params):
    package_name = params.get("package", "")
    if not ANDROID_PACKAGE_RE.fullmatch(package_name):
        _notify("Invalid Android package name")
        return
    app = next((row for row in STORE.list_apps() if row["package_name"] == package_name), None)
    if not app:
        _notify("App not found")
        return

    # Avoid Kodi's plugin-folder browser: entering Umbrella network folders
    # crashes Kodi on this Shield.
    selected = xbmcgui.Dialog().input(
        "Enter Umbrella network plugin path",
        defaultt=(app.get("feed_path") or "plugin://plugin.video.umbrella/"),
    ).strip()
    if not selected:
        return
    if not APP_FEED_PATH_RE.fullmatch(selected):
        _notify("Enter a Kodi plugin:// feed path")
        return
    STORE.update_app_feed(package_name, selected)
    group_id = int(params.get("group_id", 0))
    if group_id:
        _refresh_launcher_group(group_id)
    _notify("Live content feed saved")
    xbmc.executebuiltin("Container.Refresh")



def _choose_app_umbrella_feed(params):
    package_name = params.get("package", "")
    if not ANDROID_PACKAGE_RE.fullmatch(package_name):
        _notify("Invalid Android package name")
        _finish()
        return
    networks = _umbrella_network_catalog()
    if not networks:
        _notify("Couldn't read Umbrella's network list")
        _finish()
        return
    for network in networks:
        _folder(network["title"], _url(
            action="app_set_umbrella_feed",
            package=package_name,
            network_id=network["network_id"],
        ))
    _finish()


def _set_app_umbrella_feed(params):
    package_name = params.get("package", "")
    if not ANDROID_PACKAGE_RE.fullmatch(package_name):
        _notify("Invalid Android package name")
        _finish()
        return
    network_id = str(params.get("network_id") or "")
    network = next((row for row in _umbrella_network_catalog()
                    if row["network_id"] == network_id), None)
    if not network:
        _notify("Umbrella network not found")
        _finish()
        return
    STORE.update_app_feed(
        package_name,
        _umbrella_network_target(network["title"], network_id),
    )
    _notify("%s feed saved for app" % network["title"])
    xbmc.executebuiltin("Container.Refresh")
    _finish()


def _app_filtered_feed(params):
    """Proxy an add-on video directory while hiding its pagination button."""
    path = str(params.get("path") or "").strip()
    if not _valid_hero_source(path) or "plugin.video.kodihome" in path.lower():
        _notify("Invalid app content feed")
        _finish()
        return
    # Cache only external launcher hero listings, not playback or library state.
    cache_key = "KodiHome.HeroCache." + hashlib.sha256(path.encode("utf-8")).hexdigest()
    home = xbmcgui.Window(10000)
    rows = None
    try:
        cached = json.loads(home.getProperty(cache_key) or "{}")
        if 0 <= time.time() - cached.get("time", 0) < 120:
            rows = cached.get("rows")
    except (ValueError, TypeError):
        pass
    try:
        if rows is None:
            rows = _rpc("Files.GetDirectory", {
            "directory": path,
            "media": "video",
            "properties": [
                "title", "thumbnail", "art", "plot", "year",
                "genre", "rating", "runtime", "season", "episode",
                "showtitle", "playcount", "mpaa", "uniqueid",
            ],
            }).get("files", [])
            if rows:
                home.setProperty(cache_key, json.dumps({"time": time.time(), "rows": rows}))
    except Exception as exc:
        xbmc.log("Kodi Home: app feed listing failed: %s" % exc, xbmc.LOGWARNING)
        _notify("Couldn't load this app's feed")
        _finish()
        return
    for row in rows:
        title = str(row.get("title") or row.get("label") or "").strip()
        if re.match(r"^next\s+page(?:\s*\(\s*\d+\s*\))?$", title, re.IGNORECASE):
            continue
        target = str(row.get("file") or "").strip()
        if not target:
            continue
        filetype = str(row.get("filetype") or "").lower()
        is_folder = filetype in ("directory", "folder") or bool(row.get("isFolder"))
        info = {
            key: row[key] for key in (
                "title", "year", "genre", "rating", "runtime", "season",
                "episode", "showtitle", "mediatype", "playcount", "plot", "mpaa",
            ) if row.get(key) not in (None, "", [])
        }
        ratings = row.get("ratings") or {}
        imdb = ratings.get("imdb") or {}
        if isinstance(imdb, dict) and imdb.get("rating"):
            info["rating"] = imdb["rating"]
        if row.get("type") in ("movie", "tvshow", "episode"):
            info["mediatype"] = row["type"]
        elif row.get("showtitle") and row.get("season") is not None and row.get("episode") is not None and int(row["season"]) >= 0 and int(row["episode"]) >= 0:
            info["mediatype"] = "episode"
        elif not is_folder and target.startswith("plugin://plugin.video.umbrella/") and not row.get("showtitle"):
            info["mediatype"] = "movie"
        if row.get("showtitle"):
            info["tvshowtitle"] = row["showtitle"]
        if not info.get("title"):
            info["title"] = title
        if not info.get("mediatype") and not is_folder:
            info["mediatype"] = "video"
        art = dict(row.get("art") or {})
        if row.get("thumbnail") and not art.get("thumb"):
            art["thumb"] = row["thumbnail"]
        _video_item(title or "Untitled", target, info, art=art, folder=is_folder,
                    imdb_rating=imdb.get("rating") if isinstance(imdb, dict) else None)
    _finish()



def _progress_sources(params):
    """Browse external folders and expose a selectable enriched widget URL."""
    path = str(params.get("path") or "")
    if not path:
        _folder("Movie library", _url(action="progress_sources", path="videodb://movies/"))
        _folder("TV library", _url(action="progress_sources", path="videodb://tvshows/"))
        try:
            addons = _rpc("Addons.GetAddons", {"type": "xbmc.addon.video", "enabled": True,
                          "properties": ["name"]}).get("addons", [])
            for addon in addons:
                if addon.get("addonid") and addon["addonid"] != ADDON_ID:
                    _folder(addon.get("name") or addon["addonid"],
                            _url(action="progress_sources", path="plugin://" + addon["addonid"] + "/"))
        except Exception as exc:
            xbmc.log("Kodi Home: progress source picker: %s" % exc, xbmc.LOGWARNING)
    elif _valid_hero_source(path) and "plugin.video.kodihome" not in path.lower():
        _folder("Use this folder with local progress", _url(action="progress_widget", path=path))
        try:
            rows = _rpc("Files.GetDirectory", {"directory": path, "media": "video"}).get("files", [])
            for row in rows:
                target = str(row.get("file") or "")
                if row.get("filetype") == "directory" and _valid_hero_source(target) and "plugin.video.kodihome" not in target.lower():
                    _folder(row.get("label") or target, _url(action="progress_sources", path=target))
        except Exception as exc:
            xbmc.log("Kodi Home: progress source browse: %s" % exc, xbmc.LOGWARNING)
    _finish()


def _progress_widget(params):
    """Opt-in external widget with local playback indicators."""
    started = time.perf_counter()
    path = str(params.get("path") or "").strip()
    if not _valid_hero_source(path) or "plugin.video.kodihome" in path.lower():
        _notify("Invalid app content feed")
        _finish()
        return
    # Reuse recent external feed metadata for playback-only refreshes.
    # Manual refreshes and native library queries always fetch live data.
    # Bound the session cache to 16 slots; verify the full digest on reads.
    digest = hashlib.sha256(path.encode("utf-8")).hexdigest()
    cache_key = "KodiHome.FeedCache.%d" % (int(digest[:8], 16) % 16)
    home = xbmcgui.Window(10000)
    rows = None
    cache_source = "miss"
    disk_age = None
    manual = str(params.get("khrefresh") or "")
    if path.startswith("plugin://") and not manual:
        try:
            cached = json.loads(home.getProperty(cache_key) or "{}")
            if cached.get("digest") == digest and cached.get("manual") == manual and 0 <= time.time() - cached.get("time", 0) < 120:
                rows = cached.get("rows")
                if not isinstance(rows, list):
                    rows = None
                else:
                    cache_source = "memory"
        except (ValueError, TypeError):
            rows = None
    cache_dir = xbmcvfs.translatePath("special://profile/addon_data/%s/feed-cache" % ADDON_ID)
    cache_file = os.path.join(cache_dir, digest + ".json")
    if rows is None and path.startswith("plugin://") and not manual:
        try:
            with open(cache_file, "r", encoding="utf-8") as stream:
                saved = json.load(stream)
            disk_age = time.time() - float(saved.get("time") or 0)
            if (saved.get("digest") == digest and 0 <= disk_age < 24 * 60 * 60
                    and isinstance(saved.get("rows"), list)):
                rows = saved["rows"]
                cache_source = "disk"
        except (OSError, ValueError, TypeError):
            rows = None
    try:
        if rows is None:
            cache_source = "provider"
            rows = _rpc("Files.GetDirectory", {
                "directory": path,
                "media": "video",
                "properties": [
                    "title", "thumbnail", "art", "plot", "year",
                    "genre", "rating", "runtime", "season", "episode",
                    "showtitle", "playcount", "mpaa", "uniqueid",
                ],
                }).get("files", [])
            if path.startswith("plugin://") and rows:
                try:
                    payload = json.dumps({"digest": digest, "time": time.time(), "manual": manual, "rows": rows})
                    if len(payload) <= 262144:
                        home.setProperty(cache_key, payload)
                except (ValueError, TypeError):
                    pass
                try:
                    os.makedirs(cache_dir, exist_ok=True)
                    with open(cache_file, "w", encoding="utf-8") as stream:
                        json.dump({"digest": digest, "time": time.time(), "rows": rows}, stream,
                                  ensure_ascii=False, separators=(",", ":"))
                except (OSError, ValueError, TypeError):
                    pass
    except Exception as exc:
        xbmc.log("Kodi Home: app feed listing failed: %s" % exc, xbmc.LOGWARNING)
        _notify("Couldn't load this app's feed")
        _finish()
        return
    if disk_age is not None and disk_age >= 5 * 60:
        delay = 20 + int(digest[:4], 16) % 36
        command = "RunPlugin(%s)" % _url(action="refresh_feed_cache", path=path)
        xbmc.executebuiltin("AlarmClock(KodiHomeFeed%s,%s,00:%02d,silent)" %
                            (digest[:8], command, delay))
    for row in rows:
        title = str(row.get("title") or row.get("label") or "").strip()
        target = str(row.get("file") or "").strip()
        if not target:
            continue
        filetype = str(row.get("filetype") or "").lower()
        is_folder = filetype in ("directory", "folder") or bool(row.get("isFolder"))
        info = {
            key: row[key] for key in (
                "title", "year", "genre", "rating", "runtime", "season",
                "episode", "showtitle", "mediatype", "playcount", "plot", "mpaa",
            ) if row.get(key) not in (None, "", [])
        }
        ratings = row.get("ratings") or {}
        imdb = ratings.get("imdb") or {}
        if isinstance(imdb, dict) and imdb.get("rating"):
            info["rating"] = imdb["rating"]
        if row.get("type") in ("movie", "tvshow", "episode"):
            info["mediatype"] = row["type"]
        if not info.get("title"):
            info["title"] = title
        if not info.get("mediatype") and info.get("showtitle") and "season" in info and "episode" in info:
            info["mediatype"] = "episode"
        if not info.get("mediatype") and not is_folder:
            info["mediatype"] = "video"
        art = dict(row.get("art") or {})
        if row.get("thumbnail") and not art.get("thumb"):
            art["thumb"] = row["thumbnail"]
        if row.get("id") and row.get("type") in ("movie", "tvshow", "episode") and path.startswith("videodb://"):
            info["dbid"] = row["id"]
        _video_item(title or "Untitled", target, info, art=art, folder=is_folder,
                    imdb_rating=imdb.get("rating") if isinstance(imdb, dict) else None)
    _perf("widget", started, source=cache_source, rows=len(rows), path=path[:96])
    _finish()


def _refresh_feed_cache(params):
    """Refresh one persisted external feed without rebuilding a visible row."""
    path = str(params.get("path") or "").strip()
    if not _valid_hero_source(path) or "plugin.video.kodihome" in path.lower():
        return
    digest = hashlib.sha256(path.encode("utf-8")).hexdigest()
    try:
        rows = _rpc("Files.GetDirectory", {
            "directory": path, "media": "video",
            "properties": ["title", "thumbnail", "art", "plot", "year", "genre",
                           "rating", "runtime", "season", "episode", "showtitle",
                           "playcount", "mpaa", "uniqueid"],
        }).get("files", [])
        if rows:
            cache_dir = xbmcvfs.translatePath("special://profile/addon_data/%s/feed-cache" % ADDON_ID)
            os.makedirs(cache_dir, exist_ok=True)
            with open(os.path.join(cache_dir, digest + ".json"), "w", encoding="utf-8") as stream:
                json.dump({"digest": digest, "time": time.time(), "rows": rows}, stream,
                          ensure_ascii=False, separators=(",", ":"))
    except Exception as exc:
        xbmc.log("Kodi Home: background feed refresh failed: %s" % exc, xbmc.LOGDEBUG)


def _valid_hero_source(path):
    return bool(APP_FEED_PATH_RE.fullmatch(path) or
                re.fullmatch(r"videodb://[A-Za-z0-9_./%?=&+%-]*", path))


def _pick_hero_source():
    """Navigate directory listings explicitly; never launch a playable item."""
    dialog = xbmcgui.Dialog()
    stack = []
    roots = [("Kodi favourites", "hero:favourites"),
             ("Movie library", "videodb://movies/"),
             ("TV library", "videodb://tvshows/")]
    try:
        addons = _rpc("Addons.GetAddons", {
            "type": "xbmc.addon.video", "enabled": True,
            "properties": ["name"]}).get("addons", [])
        roots.extend((row.get("name") or row["addonid"], "plugin://" + row["addonid"] + "/")
                     for row in addons if row.get("addonid") != ADDON_ID)
    except Exception:
        pass
    while True:
        current = stack[-1] if stack else ""
        if current:
            try:
                if current == "hero:favourites":
                    favourites = _rpc("Favourites.GetFavourites", {"properties": ["windowparameter", "path"]}).get("favourites", [])
                    rows = [{"label": row.get("title"), "file": row.get("windowparameter") or row.get("path") or "", "filetype": "directory"} for row in favourites if row.get("type") == "window"]
                else:
                    rows = _rpc("Files.GetDirectory", {"directory": current, "media": "video"}).get("files", [])
            except Exception:
                _notify("Unable to open this folder")
                stack.pop()
                continue
            entries = [(row.get("label") or row.get("file"), row.get("file", ""))
                       for row in rows if row.get("filetype") == "directory"
                       and _valid_hero_source(row.get("file", ""))
                       and "plugin.video.kodihome" not in row.get("file", "").lower()]
            labels = (["Back"] if current == "hero:favourites" else ["Use this folder", "Back"]) + [name for name, _ in entries]
        else:
            entries = roots
            labels = [name for name, _ in entries]
        choice = dialog.select("Choose hero source", labels)
        if choice < 0:
            return None
        if current == "hero:favourites":
            if choice == 0:
                stack.pop()
                continue
            choice -= 1
        elif current:
            if choice == 0:
                return current
            if choice == 1:
                stack.pop()
                continue
            choice -= 2
        stack.append(entries[choice][1])


def _edit_app_feed(params):
    package_name = params.get("package", "")
    if not ANDROID_PACKAGE_RE.fullmatch(package_name):
        return
    feed_path = _pick_hero_source()
    if feed_path is None:
        return
    STORE.update_app_feed(package_name, feed_path)
    _notify("Hero source saved")
    xbmc.executebuiltin("Container.Refresh")


def _use_youtube_public_feed(params):
    package_name = params.get("package", "")
    if package_name != "com.google.android.youtube.tv":
        _notify("This preset is for the YouTube app")
        return
    if not ANDROID_PACKAGE_RE.fullmatch(package_name):
        _notify("Invalid Android package name")
        return
    STORE.update_app_feed(package_name, YOUTUBE_PUBLIC_FEED_PATH)
    _notify("YouTube public feed set")
    xbmc.executebuiltin("Container.Refresh")


def _use_bbc_iplayer_popular_feed(params):
    package_name = params.get("package", "")
    if not ANDROID_PACKAGE_RE.fullmatch(package_name):
        _notify("Invalid Android package name")
        return
    app = next((row for row in STORE.list_apps() if row["package_name"] == package_name), None)
    if not app:
        _notify("App not found")
        return
    if _default_app_feed(app) != BBC_IPLAYER_POPULAR_FEED_PATH:
        _notify("Install the Kodi iPlayer WWW add-on to use this feed")
        return
    STORE.update_app_feed(package_name, BBC_IPLAYER_POPULAR_FEED_PATH)
    _notify("BBC iPlayer popular feed set")
    xbmc.executebuiltin("Container.Refresh")


def _open_app_feed(params):
    package_name = params.get("package", "")
    if not ANDROID_PACKAGE_RE.fullmatch(package_name):
        _notify("Invalid Android package name")
        return
    app = next((row for row in STORE.list_apps() if row["package_name"] == package_name), None)
    if not app:
        _notify("App not found")
        return
    feed_path = (app.get("feed_path") or _default_app_feed(app)).strip()
    if not feed_path:
        _notify("Set a live feed path for this app first")
        return
    if not APP_FEED_PATH_RE.fullmatch(feed_path):
        _notify("The saved live feed path is invalid")
        return
    xbmc.executebuiltin("ActivateWindow(Videos,%s,return)" % feed_path, wait=True)




def _app_spotlight_seed():
    """Provide one hidden item so the app-feed container can accept focus."""
    _folder("Loading app spotlight", _url(action="root"))
    _finish()



def _edit_app_background_folder(params):
    package_name = params.get("package", "")
    if not ANDROID_PACKAGE_RE.fullmatch(package_name):
        _notify("Invalid Android package name")
        return
    if params.get("clear") == "true":
        STORE.update_app_artwork(package_name, "fanart_folder", "")
        _notify("Rotating background cleared")
        xbmc.executebuiltin("Container.Refresh")
        return

    selected = xbmcgui.Dialog().browseSingle(
        0,
        "Choose app background image folder",
        "pictures",
    )
    if selected:
        STORE.update_app_artwork(package_name, "fanart_folder", selected)
        _notify("Rotating background folder saved")
        xbmc.executebuiltin("Container.Refresh")




def _diagnostics():
    home = xbmcgui.Window(10000)
    def prop(key):
        return home.getProperty("KodiHome.Diagnostic" + key) or "-"
    def version(addon_id):
        try:
            return xbmcaddon.Addon(addon_id).getAddonInfo("version")
        except Exception:
            return "unavailable"
    try:
        heartbeat = int(prop("Heartbeat"))
        service = "running" if 0 <= time.time() - heartbeat < 10 else "stale"
    except ValueError:
        service = "not observed"
    try:
        path = xbmcvfs.translatePath("special://skin/shortcuts/skinvariables-shortcut-config.json")
        with open(path, encoding="utf-8") as handle:
            config = json.load(handle)
        favourites = sum(1 for choices in config.values() if isinstance(choices, list) for item in choices if isinstance(item, dict) and "action=kodi_favourites" in item.get("path", ""))
        config_status = str(favourites) + " entries"
    except Exception as exc:
        config_status = type(exc).__name__
    try:
        response = json.loads(xbmc.executeJSONRPC(json.dumps({"jsonrpc":"2.0","id":1,"method":"Favourites.GetFavourites","params":{"properties":["path","window","windowparameter"]}})))
        favourites_rows = response["result"].get("favourites", [])
        eligible = sum(1 for row in favourites_rows if row.get("type") == "window" and str(row.get("windowparameter") or row.get("path") or "").startswith(("plugin://", "videodb://", "library://", "special://", "musicdb://")))
        rpc_status = "%d/%d folders" % (eligible, len(favourites_rows))
    except Exception as exc:
        rpc_status = type(exc).__name__
    try:
        rows = json.loads(prop("Rows"))
    except ValueError:
        rows = {}
    badge_count = sum(1 for kind in ("U", "PG", "12", "12A", "15", "18") if xbmcvfs.exists("special://skin/media/flags/color/mpaa/UK %s.png" % kind))
    lines = [
        "Home %s | Skin %s | SV %s" % (version("plugin.video.kodihome"), version(xbmc.getSkinDir()), version("script.skinvariables")),
        "Service: %s | Notice: %s" % (service, prop("Notification")),
        "Favourites: config %s | RPC %s" % (config_status, rpc_status),
        "Picker calls: " + prop("FavouriteBrowse"),
        "Focus: " + prop("Focus"),
        prop("Nav"),
        "Helper: " + prop("Helper") + " | Error: " + prop("Error"),
        "Loose UK badges: %d/6" % badge_count,

        "Widgets: I=IMDb | RT=Tomatoes | UK=cert",
    ]
    try:
        alternatives = json.loads(prop("Alternatives"))
    except ValueError:
        alternatives = {}
    entries = [rows[key] for key in sorted(rows, key=int)]
    lines.extend("  |  ".join(entries[i:i+2]) for i in range(0, len(entries), 2))
    if not entries:
        lines.append("No Home widget samples yet")
    lines.append("Alt ratings / media type / helper container:")
    lines.extend(alternatives[key] for key in sorted(alternatives, key=int))
    xbmcgui.Dialog().textviewer("Kodi Home - Diagnostics", "\\n".join(lines).replace("\\n", "\n"))
    _finish()


def _root():
    _folder("Playback Diagnostics", _url(action="playback_diagnostics"))
    _folder("TMDb / Umbrella Diagnostics", _url(action="integration_diagnostics"))
    if xbmcgui.Window(10000).getProperty("KodiHome.TraktScrobbler") in (
            "authorization_required", "provider_missing"):
        _folder("Authorise Trakt for TMDb Helper", _url(action="authorize_trakt"))
    _folder("Diagnostics", _url(action="diagnostics"))
    _folder("On Deck", _url(action="on_deck"))
    _folder("TMDb Helper widget sources", _url(action="tmdb_helper_sources"))
    _folder("Legacy local Continue Watching", _url(action="local_continue_watching"))
    _folder("Browse Series", _url(action="browse_series"))
    _folder("Widgets with local progress", _url(action="progress_sources"))
    _folder("Apps", _url(action="apps"))
    _folder("Kodi Favourites", _url(action="kodi_favourites"))
    _folder("Umbrella Networks widget", _url(action="umbrella_folder_widget"))
    _folder("Configure Umbrella Networks widget", _url(action="umbrella_widget_configure"))
    _folder("Watchlist", _url(action="watchlist"))
    _folder("Add from Kodi library", _url(action="add_library"))
    _finish()


def _watchlist():
    _folder("All", _url(action="watchlist_items", bucket="all"))
    _folder("Released", _url(action="watchlist_items", bucket="released"))
    _folder("Unreleased", _url(action="watchlist_items", bucket="unreleased"))
    _finish()


def _decode_row(row):
    result = dict(row)
    for source, target in (("art_json", "art"), ("metadata_json", "metadata")):
        try:
            result[target] = json.loads(result.get(source) or "{}")
        except (TypeError, ValueError):
            result[target] = {}
    return result


def _series_tmdb_id(row):
    """Recover the parent-series TMDb id from every durable source we keep."""
    metadata = row.get("metadata") or {}
    candidates = [metadata.get("series_ids") or {}]
    try:
        source = json.loads(row.get("source_metadata_json") or "{}")
        candidates.append(source.get("series_ids") or {})
    except (TypeError, ValueError):
        pass
    try:
        query = parse_qs(urlparse(str(row.get("file_path") or "")).query)
        for key in ("tmdb", "tmdb_id", "tvshow_tmdb", "tmdbId"):
            value = str((query.get(key) or [""])[0]).strip()
            if value.isdigit():
                return value
    except (TypeError, ValueError):
        pass
    for ids in candidates:
        value = str((ids or {}).get("tmdb") or "").strip()
        if value.isdigit():
            return value
    return ""


def _search_series_tmdb_id(row):
    """Resolve a missing legacy parent id without accepting a title mismatch."""
    show = str(row.get("show_title") or "").strip()
    if not show:
        return ""
    try:
        directory = "plugin://plugin.video.themoviedb.helper/?" + urlencode({
            "info": "search", "type": "tv", "query": show, "widget": "true",
        })
        results = _rpc("Files.GetDirectory", {
            "directory": directory,
            "properties": ["title", "showtitle", "year", "premiered", "uniqueid"],
        }).get("files", [])
        normalise = lambda value: " ".join(str(value or "").casefold().split())
        expected = normalise(show)
        expected_year = str((row.get("metadata") or {}).get("series_year") or "")[:4]
        matches = [item for item in results
                   if normalise(item.get("showtitle") or item.get("title")) == expected]
        if expected_year:
            dated = [item for item in matches
                     if str(item.get("year") or item.get("premiered") or "")[:4] == expected_year]
            matches = dated or matches
        if len(matches) == 1:
            value = str((matches[0].get("uniqueid") or {}).get("tmdb") or "").strip()
            if value.isdigit():
                return value
    except Exception as exc:
        xbmc.log("Kodi Home: parent series search failed for %s: %s" % (show, exc),
                 xbmc.LOGDEBUG)
    return ""


def _history_remaining_episodes(row, cached_only=False):
    """Count released episodes from Kodi Home's own watch position forward."""
    started = time.perf_counter()
    show = row.get("show_title") or ""
    if cached_only:
        return _cached_series_count(show)
    anchor = STORE.get_series_progress_anchor(show)
    if not anchor:
        return None
    completed = STORE.list_completed_episode_coordinates(show)
    anchor_position = (int(anchor[0]), int(anchor[1]))
    # The badge is a forward-looking queue from the user's current watch
    # position, not an audit of gaps in their older history. Start at the
    # highest locally tracked episode. A completed anchor is removed by the
    # completed set; an in-progress anchor remains included. Later released
    # seasons are still included by the provider walk below.
    boundary = anchor_position
    cached = STORE.get_series_episode_count(show, max_age_seconds=6 * 60 * 60)
    if cached is not None:
        return cached
    tmdb_id = _series_tmdb_id(row) or _search_series_tmdb_id(row)
    if not tmdb_id.isdigit():
        return STORE.get_series_episode_count(show)
    try:
        seasons_path = "plugin://plugin.video.themoviedb.helper/?" + urlencode({
            "info": "seasons", "tmdb_type": "tv", "tmdb_id": tmdb_id,
            "widget": "true",
        })
        seasons = _rpc("Files.GetDirectory", {"directory": seasons_path,
            "properties": ["season", "premiered"]}).get("files", [])
        # Seasons behind the local watch position cannot contribute to the
        # remaining count. Skipping them prevents dozens of provider calls for
        # long-running shows while the home screen is being navigated.
        season_numbers = sorted({int(item.get("season") or 0) for item in seasons
                                 if int(item.get("season") or 0) >= boundary[0]})
        if not season_numbers:
            return STORE.get_series_episode_count(show)
        today = date.today().isoformat()
        unwatched = set()
        monitor = xbmc.Monitor()
        player = xbmc.Player()
        for season in season_numbers:
            # Do not compete with playback or shutdown for provider requests.
            if monitor.abortRequested() or player.isPlaying():
                return STORE.get_series_episode_count(show)
            episodes_path = "plugin://plugin.video.themoviedb.helper/?" + urlencode({
                "info": "episodes", "tmdb_type": "tv", "tmdb_id": tmdb_id,
                "season": season, "widget": "true",
            })
            episodes = _rpc("Files.GetDirectory", {"directory": episodes_path,
                "properties": ["season", "episode", "premiered"]}).get("files", [])
            for episode in episodes:
                coordinate = (int(episode.get("season") or season),
                              int(episode.get("episode") or 0))
                premiered = str(episode.get("premiered") or "")[:10]
                after_history = coordinate >= boundary
                current_unfinished = bool(anchor[2] and coordinate == anchor_position)
                if (coordinate[0] > 0 and coordinate[1] > 0 and
                        coordinate not in completed and (after_history or current_unfinished) and
                        premiered and premiered <= today):
                    unwatched.add(coordinate)
        remaining = len(unwatched)
        previous = STORE.get_series_episode_count(show)
        STORE.save_series_episode_count(show, remaining)
        if previous != remaining:
            xbmcgui.Window(10000).setProperty("KodiHome.PlaybackRevision", str(time.time_ns()))
        _perf("episode_count", started, show=show[:64], remaining=remaining,
              seasons=len(season_numbers))
        return remaining
    except Exception as exc:
        xbmc.log("Kodi Home: history remaining count failed for %s: %s" % (show, exc),
                 xbmc.LOGDEBUG)
        return STORE.get_series_episode_count(show)


def _continue_item(row, next_episode=False, cached_only=False):
    row = _decode_row(row)
    if next_episode:
        row = _prepare_next_episode(row, cached_only=cached_only)
    elif not cached_only and row.get("media_type") == "movie" and not (row.get("metadata") or {}).get("plot"):
        row = _refresh_movie_metadata(row)
    elif not cached_only and row.get("media_type") == "episode" and not (row.get("metadata") or {}).get("plot"):
        # Current episodes need the same exact SxxExx enrichment as queued
        # next episodes. Previously this happened only after the item played,
        # leaving the Continue Watching information panel blank.
        row = _refresh_episode_metadata(row)
    position = float(row.get("position_seconds") or 0)
    duration = float(row.get("duration_seconds") or 0)
    percent = int(min(100, max(0, round(position * 100 / duration)))) if duration else 0
    title = row.get("title") or "Untitled"
    if row.get("media_type") == "episode":
        title = "%s · S%02dE%02d · %s" % (
            row.get("show_title") or "Series", int(row.get("season") or 0),
            int(row.get("episode") or 0), title)
    properties = {
        "KodiHome.LocalProgress": "true",
        "KodiHome.ProgressPercent": str(percent),
        "KodiHome.NextEpisode": "true" if next_episode else "false",
    }
    remaining = _history_remaining_episodes(row, cached_only=cached_only)
    if remaining is not None:
        properties["KodiHome.HistoryRemaining"] = str(remaining)
    context = [] if next_episode else [
        ("Play from beginning", _url(action="play_local", key=row["item_key"], next="0", beginning="1")),
        ("Remove from Continue Watching", _url(action="hide_continue", key=row["item_key"])),
    ]
    info = {"title": row.get("title") or "", "mediatype": row.get("media_type") or "video",
            "year": row.get("year") or 0, "tvshowtitle": row.get("show_title") or "",
            "season": row.get("season") or 0, "episode": row.get("episode") or 0,
            "plot": (row.get("metadata") or {}).get("plot") or ""}
    for source, target_field in (("runtime", "duration"), ("rating", "rating"), ("mpaa", "mpaa"), ("premiered", "premiered")):
        value = (row.get("metadata") or {}).get(source)
        if value:
            info[target_field] = value
    target = _url(action="play_local", key=row["item_key"], next="1" if next_episode else "0")
    _video_item(title, target, info, art=row.get("art"), context=context,
                properties=properties, resume={"position": position, "total": duration})


def _refresh_movie_metadata(row):
    """Fill a local movie progress row without changing its playback route."""
    row = dict(row)
    metadata = dict(row.get("metadata") or {})
    art = dict(row.get("art") or {})
    ids = dict(metadata.get("uniqueid") or {})
    try:
        from urllib.parse import urlparse, parse_qs
        query = parse_qs(urlparse(row.get("file_path") or "").query)
        for provider in ("imdb", "tmdb", "tvdb"):
            if not ids.get(provider) and query.get(provider):
                ids[provider] = query[provider][0]
    except (TypeError, ValueError):
        pass

    candidates = []
    if int(row.get("kodi_db_id") or 0) > 0:
        try:
            details = _movie_details(row["kodi_db_id"])
            if details:
                candidates.append(details)
        except Exception as exc:
            xbmc.log("Kodi Home: Continue Watching movie library metadata failed: %s" % exc,
                     xbmc.LOGDEBUG)

    if not candidates:
        try:
            result = _rpc("VideoLibrary.GetMovies", {"properties": [
                "title", "year", "premiered", "plot", "genre", "art", "uniqueid",
                "rating", "mpaa", "runtime", "studio", "director",
            ]})
            wanted_title = " ".join(str(row.get("title") or "").casefold().split())
            wanted_year = int(row.get("year") or 0)
            for movie in result.get("movies", []):
                movie_ids = movie.get("uniqueid") or {}
                id_match = any(str(ids.get(key) or "") == str(movie_ids.get(key) or "")
                               for key in ("imdb", "tmdb", "tvdb") if ids.get(key))
                title_match = (" ".join(str(movie.get("title") or "").casefold().split()) ==
                               wanted_title and
                               (not wanted_year or not movie.get("year") or
                                int(movie.get("year")) == wanted_year))
                if id_match or title_match:
                    candidates.append(movie)
                    break
        except Exception as exc:
            xbmc.log("Kodi Home: Continue Watching movie scan failed: %s" % exc,
                     xbmc.LOGDEBUG)

    if not candidates and str(ids.get("tmdb") or "").isdigit():
        try:
            path = "plugin://plugin.video.themoviedb.helper/?" + urlencode({
                "info": "details", "tmdb_type": "movie", "tmdb_id": ids["tmdb"],
                "widget": "true",
            })
            candidates = _rpc("Files.GetDirectory", {
                "directory": path,
                "media": "video",
                "properties": ["title", "year", "premiered", "plot", "genre", "art",
                               "uniqueid", "rating", "mpaa", "runtime", "studio"],
            }).get("files", [])
        except Exception as exc:
            xbmc.log("Kodi Home: TMDb movie details failed: %s" % exc, xbmc.LOGDEBUG)

    details = next((item for item in candidates if item.get("plot")), None)
    if not details:
        return row
    for field in ("plot", "genre", "rating", "mpaa", "runtime", "studio", "director", "premiered"):
        if details.get(field):
            metadata[field] = details[field]
    metadata["uniqueid"] = details.get("uniqueid") or ids
    for key, value in (details.get("art") or {}).items():
        if value and not art.get(key):
            art[key] = value
    row["metadata"] = metadata
    row["art"] = art
    if not row.get("year") and details.get("year"):
        row["year"] = details["year"]
    STORE.refresh_playback_metadata(row)
    return row

def _playback_diagnostics():
    home = xbmcgui.Window(10000)
    progress = STORE.list_local_progress()
    queued = STORE.list_next_episodes()
    lines = ["Kodi Home " + xbmcaddon.Addon().getAddonInfo("version"),
             "Visible local progress: %d | Next: %d" % (len(progress), len(queued)),
             "Last directory: " + (home.getProperty("KodiHome.CWDiagnostic") or "Not observed"),
             "Revision: " + (home.getProperty("KodiHome.PlaybackRevision") or "-")]
    with STORE._connection() as connection:
        raw = [dict(row) for row in connection.execute(
            "SELECT * FROM playback_progress ORDER BY updated_at DESC, item_key")]
    lines.append("Raw playback records: %d" % len(raw))
    for label, rows in (("LOCAL RECORDS", raw), ("QUEUED NEXT", queued)):
        lines.append("")
        lines.append(label)
        for row in rows:
            key = hashlib.sha256(str(row.get("item_key", "")).encode("utf-8")).hexdigest()[:12]
            lines.append("%s | %s | %s" % (key, row.get("state", "next"), row.get("show_title") or row.get("title") or "-"))
            lines.append("S%s E%s | %s" % (row.get("season"), row.get("episode"), row.get("title") or "-"))
            lines.append("Position %ss / %ss" % (row.get("position_seconds", 0), row.get("duration_seconds", 0)))
    xbmcgui.Dialog().textviewer("Kodi Home - Playback Diagnostics", "\n".join(lines))
    _finish()


def _integration_diagnostics():
    """Show the complete TMDb Helper, Umbrella and Trakt handoff on screen."""
    home = xbmcgui.Window(10000)
    lines = [
        "TMDb / Umbrella integration",
        "",
        "Player installer: " + (home.getProperty("KodiHome.TMDbUmbrellaPlayer") or "not ready"),
        "Trakt scrobbler: " + (home.getProperty("KodiHome.TraktScrobbler") or "not checked"),
    ]
    if xbmc.getCondVisibility("System.HasAddon(plugin.video.themoviedb.helper)"):
        helper = xbmcaddon.Addon("plugin.video.themoviedb.helper")
        lines.extend([
            "Movie player: " + (helper.getSetting("default_player_movies") or "not set"),
            "Episode player: " + (helper.getSetting("default_player_episodes") or "not set"),
            "Watched provider: " + (helper.getSetting("sync_provider_watched") or "not set"),
            "Watchlist provider: " + (helper.getSetting("sync_provider_watchlist") or "not set"),
            "Scrobble provider: " + (helper.getSetting("sync_provider_scrobbling") or "not set"),
        ])
    else:
        lines.append("TMDb Helper: not installed")
    if xbmc.getCondVisibility("System.HasAddon(plugin.video.umbrella)"):
        umbrella = xbmcaddon.Addon("plugin.video.umbrella")
        lines.extend([
            "Umbrella progress source: " + (umbrella.getSetting("scrobble.source") or "0 (local)"),
            "Umbrella Trakt watched writes: " + (umbrella.getSetting("trakt.markwatched") or "false"),
        ])
    else:
        lines.append("Umbrella: not installed")
    xbmcgui.Dialog().textviewer("Kodi Home - TMDb / Umbrella", "\n".join(lines))
    _finish()


def _authorize_trakt():
    provider_id = "script.module.tmdbhelper.sync.trakt"
    if not xbmc.getCondVisibility("System.HasAddon(%s)" % provider_id):
        _notify("TMDbHelper Trakt provider is not installed")
        _finish()
        return
    xbmc.executebuiltin("RunScript(%s,action=authenticate)" % provider_id)
    xbmcgui.Window(10000).setProperty("KodiHome.TraktScrobbler", "authorizing")
    _notify("Complete Trakt authorisation; Kodi Home will update automatically")
    _finish()


def _tmdb_helper_path(**params):
    """Build one documented TMDb Helper directory route."""
    return TMDB_HELPER_BASE + "?" + urlencode(params)


def _tmdb_helper_sources():
    """Expose stable TMDb Helper sources for the user's clean widget rebuild."""
    if not xbmc.getCondVisibility("System.HasAddon(plugin.video.themoviedb.helper)"):
        _notify("TMDb Helper is not installed")
        _finish()
        return
    sources = (
        ("On Deck", _url(action="on_deck")),
        ("In-progress films", _tmdb_helper_path(info="sync_inprogress", tmdb_type="movie")),
        ("In-progress episodes", _tmdb_helper_path(info="sync_ondeck", tmdb_type="tv")),
        ("Next episodes", _tmdb_helper_path(info="sync_nextepisodes", tmdb_type="tv")),
        ("Watchlist · Films", _tmdb_helper_path(info="sync_watchlist", tmdb_type="movie")),
        ("Watchlist · Series", _tmdb_helper_path(info="sync_watchlist", tmdb_type="tv")),
        ("History · Films", _tmdb_helper_path(info="sync_history", tmdb_type="movie")),
        ("History · Series", _tmdb_helper_path(info="sync_history", tmdb_type="tv")),
        ("History · Episodes", _tmdb_helper_path(info="sync_history", tmdb_type="episode")),
        ("Popular films", _tmdb_helper_path(info="popular", tmdb_type="movie")),
        ("Popular series", _tmdb_helper_path(info="popular", tmdb_type="tv")),
        ("Trending films", _tmdb_helper_path(info="trending_week", tmdb_type="movie")),
        ("Trending series", _tmdb_helper_path(info="trending_week", tmdb_type="tv")),
    )
    for label, target in sources:
        if label == "On Deck":
            bridged_target = target
        else:
            bridged_target = _url(action="tmdb_widget", target=target)
        _folder(label, bridged_target)
    _finish()


def _tmdb_widget(params):
    """Bridge any TMDb Helper widget through exact local resume and Umbrella playback."""
    target = str((params or {}).get("target") or "").strip()
    if not target.startswith(TMDB_HELPER_BASE):
        _notify("Invalid TMDb Helper widget source")
        _finish()
        return
    properties = [
        "title", "thumbnail", "art", "plot", "year", "genre", "rating",
        "runtime", "season", "episode", "showtitle", "playcount", "mpaa",
        "uniqueid",
    ]
    try:
        rows = _rpc("Files.GetDirectory", {
            "directory": target, "media": "video", "properties": properties,
        }).get("files", [])
    except Exception as exc:
        xbmc.log("Kodi Home: TMDb widget bridge failed: %s" % exc, xbmc.LOGWARNING)
        rows = []
    for row in rows:
        _emit_tmdb_row(dict(row))
    _finish("videos")


def _on_deck_cache_file():
    profile = xbmcvfs.translatePath("special://profile/addon_data/%s" % ADDON_ID)
    return os.path.join(profile, "on-deck-cache.json")


def _on_deck_identity(row):
    """Collapse duplicate provider rows without merging different episodes."""
    media_type = str(row.get("type") or row.get("mediatype") or "").lower()
    title = _normalise_identity(row.get("title") or row.get("label"))
    show = _normalise_identity(row.get("showtitle") or row.get("tvshowtitle"))
    season = int(row.get("season") or 0)
    episode = int(row.get("episode") or 0)
    if media_type == "episode" or show or season or episode:
        return ("episode", show or title, season, episode)
    ids = row.get("uniqueid") or {}
    tmdb_id = str(ids.get("tmdb") or "") if isinstance(ids, dict) else ""
    return ("movie", tmdb_id or title, int(row.get("year") or 0))


def _fetch_on_deck_rows():
    """Merge TMDb Helper's movie, episode and next-episode directories."""
    properties = [
        "title", "thumbnail", "art", "plot", "year", "genre", "rating",
        "runtime", "season", "episode", "showtitle", "playcount", "mpaa",
        "uniqueid",
    ]
    merged, seen = [], set()
    successful_sources = 0
    for source_label, params in TMDB_ON_DECK_SOURCES:
        path = _tmdb_helper_path(**params)
        try:
            rows = _rpc("Files.GetDirectory", {
                "directory": path, "media": "video", "properties": properties,
            }).get("files", [])
        except Exception as exc:
            xbmc.log("Kodi Home: On Deck source failed %s: %s" %
                     (source_label, exc), xbmc.LOGWARNING)
            continue
        successful_sources += 1
        for raw in rows:
            row = dict(raw)
            row["KodiHome.OnDeckSource"] = source_label
            identity = _on_deck_identity(row)
            if identity in seen:
                continue
            seen.add(identity)
            merged.append(row)
    return merged if successful_sources else None


def _write_on_deck_cache(rows):
    # An empty successful response is authoritative and must clear stale items.
    # None means every provider request failed, so preserve the last good cache.
    if rows is None:
        return
    cache_file = _on_deck_cache_file()
    try:
        os.makedirs(os.path.dirname(cache_file), exist_ok=True)
        with open(cache_file, "w", encoding="utf-8") as stream:
            json.dump({"time": time.time(), "rows": rows}, stream,
                      ensure_ascii=False, separators=(",", ":"))
    except (OSError, TypeError, ValueError) as exc:
        xbmc.log("Kodi Home: On Deck cache write failed: %s" % exc, xbmc.LOGDEBUG)


def _read_on_deck_cache():
    try:
        with open(_on_deck_cache_file(), "r", encoding="utf-8") as stream:
            payload = json.load(stream)
        rows = payload.get("rows")
        if isinstance(rows, list):
            return rows, max(0, time.time() - float(payload.get("time") or 0))
    except (OSError, TypeError, ValueError):
        pass
    return None, None


def _emit_tmdb_row(row, marker="KodiHome.TMDbWidget"):
    """Emit a TMDb Helper row with shared exact-resume and playback routing."""
    title = str(row.get("title") or row.get("label") or "Untitled").strip()
    target = str(row.get("file") or "").strip()
    if not target:
        return
    filetype = str(row.get("filetype") or "").lower()
    folder = filetype in ("directory", "folder") or bool(row.get("isFolder"))
    info = {key: row[key] for key in (
        "title", "year", "genre", "rating", "runtime", "season", "episode",
        "showtitle", "mediatype", "playcount", "plot", "mpaa",
    ) if row.get(key) not in (None, "", [])}
    if row.get("type") in ("movie", "tvshow", "episode"):
        info["mediatype"] = row["type"]
    if not info.get("mediatype") and (info.get("showtitle") or
                                      ("season" in info and "episode" in info)):
        info["mediatype"] = "episode"
    info.setdefault("title", title)
    art = dict(row.get("art") or {})
    if row.get("thumbnail") and not art.get("thumb"):
        art["thumb"] = row["thumbnail"]

    # The TMDb Helper list owns discovery and metadata. Kodi Home remains the
    # authority only when it has a durable resume row for this exact item.
    # Keep series and catalogue folders browsable. Recursively bridge their
    # TMDb Helper targets so every nested playable row inherits this handoff.
    if folder and target.startswith(TMDB_HELPER_BASE):
        target = _url(action="tmdb_widget", target=target)

    match_info = dict(info)
    match_info["uniqueid"] = row.get("uniqueid") or {}
    local = _matching_local_row(match_info)
    if not folder and local and local.get("state") == "in_progress":
        target = _url(action="play_local", key=local["item_key"], next="0")
    _video_item(title, target, info, art=art, folder=folder,
                properties={marker: "true"})


def _refresh_on_deck_cache():
    if xbmc.getCondVisibility("System.HasAddon(plugin.video.themoviedb.helper)"):
        _write_on_deck_cache(_fetch_on_deck_rows())


def _on_deck(params=None):
    """Render cached TMDb Helper On Deck immediately, then refresh quietly."""
    started = time.perf_counter()
    if not xbmc.getCondVisibility("System.HasAddon(plugin.video.themoviedb.helper)"):
        _notify("TMDb Helper is not installed")
        _finish()
        return
    params = params or {}
    rows, age = _read_on_deck_cache()
    source = "disk"
    forced = bool(params.get("khprogress") or params.get("revision") or
                  params.get("khrefresh"))
    if rows is None or forced:
        source = "provider"
        fresh_rows = _fetch_on_deck_rows()
        if fresh_rows is not None:
            rows = fresh_rows
            _write_on_deck_cache(rows)
        elif rows is None:
            rows = []
    elif age is not None and age >= 5 * 60:
        xbmc.executebuiltin("AlarmClock(KodiHomeOnDeckRefresh,RunPlugin(%s),00:08,silent)" %
                            _url(action="refresh_on_deck_cache"))
    for row in rows or []:
        _emit_tmdb_row(row, "KodiHome.OnDeck")
    _perf("on_deck", started, source=source, rows=len(rows or []))
    _finish("videos")


def _continue_watching():
    started = time.perf_counter()
    from resources.lib.kodihome import ordered_continue_rows
    seen = set()
    progress, queued = STORE.list_local_progress(), STORE.list_next_episodes()
    xbmc.log("Kodi Home CW: directory handle=%s progress=%d queued=%d" %
             (HANDLE, len(progress), len(queued)), xbmc.LOGINFO)
    for row, next_episode in ordered_continue_rows(progress, queued):
        def norm(value):
            return " ".join(str(value or "").casefold().split())
        if next_episode or row.get("media_type") == "episode" or row.get("show_title"):
            if any(row.get(k) is None or int(row[k]) < 0 for k in ("season", "episode")):
                continue
            identity = ("episode", norm(row.get("show_title")), row.get("season"), row.get("episode"))
            if not identity[1] or identity[2] is None or identity[3] is None:
                identity = ("key", row["item_key"])
        else:
            identity = ("movie", norm(row.get("title")), row.get("year") or 0)
        if identity in seen:
            continue
        seen.add(identity)
        _continue_item(row, next_episode=next_episode, cached_only=True)
    xbmc.log("Kodi Home CW: directory handle=%s emitted=%d" % (HANDLE, len(seen)), xbmc.LOGINFO)
    home = xbmcgui.Window(10000)
    try:
        calls = int(home.getProperty("KodiHome.CWCalls") or "0") + 1
    except ValueError:
        calls = 1
    home.setProperty("KodiHome.CWCalls", str(calls))
    home.setProperty("KodiHome.CWDiagnostic", "Calls %d | Handle %s | Progress %d | Next %d | Emitted %d" % (calls, HANDLE, len(progress), len(queued), len(seen)))
    _perf("continue_watching", started, progress=len(progress), queued=len(queued),
          emitted=len(seen))
    _finish("videos")


def _refresh_continue_metadata():
    home = xbmcgui.Window(10000)
    key = "KodiHome.ContinueMetadataBusy"
    try:
        started = float(home.getProperty(key) or 0)
    except ValueError:
        started = 0
    if started and time.time() - started < 1800:
        return
    home.setProperty(key, str(time.time()))
    try:
        _refresh_continue_metadata_impl()
    finally:
        home.clearProperty(key)


def _refresh_continue_metadata_impl():
    from resources.lib.kodihome import ordered_continue_rows
    progress, queued = STORE.list_local_progress(), STORE.list_next_episodes()
    before = (progress, queued)
    for raw, next_episode in ordered_continue_rows(progress, queued):
        if xbmc.Monitor().abortRequested() or xbmc.Player().isPlaying():
            break
        row = _decode_row(raw)
        if next_episode:
            row = _prepare_next_episode(row)
        elif not (row.get("metadata") or {}).get("plot"):
            if row.get("media_type") == "movie":
                row = _refresh_movie_metadata(row)
            elif row.get("media_type") == "episode":
                row = _refresh_episode_metadata(row)
        _history_remaining_episodes(row)
    if before != (STORE.list_local_progress(), STORE.list_next_episodes()):
        xbmcgui.Window(10000).setProperty("KodiHome.PlaybackRevision", str(time.time_ns()))


def _prepare_next_episode(row, cached_only=False):
    row = dict(row, media_type="episode")
    metadata = dict(row.get("metadata") or {})
    try:
        source = json.loads(row.get("source_metadata_json") or "{}")
        source_art = json.loads(row.get("source_art_json") or "{}")
    except (ValueError, TypeError):
        source, source_art = {}, {}
    metadata["uniqueid"] = metadata.get("uniqueid") or source.get("uniqueid") or {}
    row["metadata"] = metadata
    art = dict(row.get("art") or {})
    for key in ("poster", "fanart", "clearlogo"):
        if not art.get(key):
            art[key] = art.get("tvshow." + key) or source_art.get("tvshow." + key) or source_art.get(key) or ""
    row["art"] = art
    if not cached_only and (row.get("title") == "Next episode" or not metadata.get("plot") or not art.get("thumb")):
        row = _refresh_episode_metadata(row, next_episode=True)
    return row


def _refresh_episode_metadata(row, next_episode=False):
    """Resolve exact episode metadata without invoking the playback provider."""
    if row.get("media_type") != "episode":
        return row
    metadata = row.get("metadata") or {}
    ids = metadata.get("series_ids") or metadata.get("uniqueid") or {}
    # TMDb TV details identify the parent, not the episode. Validate the
    # returned show title before accepting its IDs or premiere year.
    if not metadata.get("series_year") and str(ids.get("tmdb") or "").isdigit():
        try:
            directory = "plugin://plugin.video.themoviedb.helper/?" + urlencode({
                "info": "details", "tmdb_type": "tv", "tmdb_id": ids["tmdb"], "widget": "true"})
            shows = _rpc("Files.GetDirectory", {"directory": directory,
                "properties": ["title", "showtitle", "year", "premiered", "uniqueid"]}).get("files", [])
            norm = lambda value: " ".join(str(value or "").casefold().split())
            show = next((entry for entry in shows if norm(entry.get("showtitle") or entry.get("title")) == norm(row.get("show_title"))), None)
            if show:
                parent_ids = dict(show.get("uniqueid") or {})
                parent_ids.setdefault("tmdb", ids["tmdb"])
                parent_year = show.get("year") or str(show.get("premiered") or "")[:4]
                if parent_year:
                    metadata = dict(metadata, series_ids=parent_ids, series_year=parent_year)
                    row = dict(row, metadata=metadata)
                    ids = parent_ids
        except Exception as exc:
            xbmc.log("Kodi Home: parent series lookup failed: %s" % exc, xbmc.LOGDEBUG)
    if not any(str(ids.get(key) or "").strip() for key in ("imdb", "tmdb", "tvdb")):
        return row
    lookups = []
    if str(ids.get("tmdb") or "").isdigit():
        lookups.append(("TMDb Helper", "plugin://plugin.video.themoviedb.helper/?" + urlencode({
            "info": "episodes", "tmdb_type": "tv", "tmdb_id": ids["tmdb"],
            "season": row.get("season") or 0, "widget": "true",
        })))
    properties = ["title", "showtitle", "season", "episode", "year",
                  "plot", "art", "uniqueid", "runtime", "rating", "mpaa", "premiered", "file"]
    for provider, directory in lookups:
        try:
            files = _rpc("Files.GetDirectory", {
                "directory": directory, "properties": properties,
            }).get("files", [])
            exact = next((entry for entry in files
                          if int(entry.get("season") or -1) == int(row.get("season") or -2)
                          and int(entry.get("episode") or -1) == int(row.get("episode") or -2)), None)
            if not exact:
                xbmc.log("Kodi Home: %s returned no exact S%02dE%02d metadata" %
                         (provider, int(row.get("season") or 0), int(row.get("episode") or 0)),
                         xbmc.LOGDEBUG)
                continue
            enriched = dict(row)
            enriched.update({"title": exact.get("title") or row.get("title") or "",
                             "show_title": exact.get("showtitle") or row.get("show_title") or "",
                             "year": exact.get("year") or row.get("year"),
                             "season": exact.get("season"), "episode": exact.get("episode"),
                             # Metadata providers must never replace Umbrella playback.
                             "file_path": row.get("file_path") or "",
                             "art": exact.get("art") or row.get("art") or {}})
            enriched_metadata = dict(metadata)
            enriched_metadata.update({"plot": exact.get("plot") or metadata.get("plot") or "",
                                      "uniqueid": ids})
            enriched["metadata"] = enriched_metadata
            for field in ("runtime", "rating", "mpaa", "premiered"):
                if exact.get(field):
                    enriched_metadata[field] = exact[field]
            if next_episode:
                STORE.save_next_episode(enriched, row["source_item_key"],
                                        unavailable=bool(row.get("unavailable")), touch=False)
            else:
                STORE.refresh_playback_metadata(enriched)
            xbmc.log("Kodi Home: refreshed exact episode metadata from %s" % provider,
                     xbmc.LOGINFO)
            return enriched
        except Exception as exc:
            xbmc.log("Kodi Home: exact %s episode metadata failed: %s" % (provider, exc),
                     xbmc.LOGDEBUG)
    return row


def _play_local(params):
    key = params.get("key", "")
    is_next = params.get("next") == "1"
    rows = STORE.list_next_episodes() if is_next else STORE.list_local_progress()
    row = next((_decode_row(value) for value in rows if value.get("item_key") == key), None)
    if not row:
        _notify("This Continue Watching item is no longer available")
        return
    if is_next:
        row = _prepare_next_episode(row)
    from resources.lib.kodihome import preferred_umbrella_replay_path, safe_saved_replay_path
    stored = safe_saved_replay_path(row.get("file_path"))
    # Only reuse a captured Umbrella route if it is a playable entry point.
    if stored.startswith("plugin://plugin.video.umbrella/"):
        from urllib.parse import urlparse, parse_qs
        action = parse_qs(urlparse(stored).query).get("action", [""])[0]
        if action != "play_Item":
            stored = ""
    verified = safe_saved_replay_path((row.get("metadata") or {}).get("verified_umbrella_route"))
    # Prefer one freshly generated minimal Umbrella route. Captured routes can
    # contain stale resolver state that produces a failed search before
    # Umbrella retries. Keep them only as compatibility fallbacks.
    path = preferred_umbrella_replay_path(row, verified, stored)
    if not path:
        _notify("The next episode is recorded but its source is unavailable")
        if HANDLE >= 0:
            xbmcplugin.setResolvedUrl(HANDLE, False, xbmcgui.ListItem())
        return
    if not row.get("file_path"):
        xbmc.log("Kodi Home: using reconstructed Umbrella playback route for %s" % key,
                 xbmc.LOGINFO)
    start = 0 if is_next or params.get("beginning") == "1" else int(float(row.get("position_seconds") or 0))
    xbmcgui.Window(10000).setProperty("KodiHome.ResumeRequest", json.dumps({
        "key": row["item_key"], "seconds": start, "expires": time.time() + 60,
        "checkpoint_on_stop": not is_next and params.get("beginning") != "1",
        "identity": {k: row.get(k) for k in ("media_type", "title", "show_title", "season",
                                                "episode", "year", "kodi_db_id", "art", "metadata")},
    }))
    db_id = int(row.get("kodi_db_id") or 0)
    if db_id:
        _play_library(row.get("media_type"), db_id, start)
        return
    info = {"title": row.get("title") or "", "mediatype": row.get("media_type") or "video",
            "year": row.get("year") or 0, "tvshowtitle": row.get("show_title") or "",
            "season": row.get("season") or 0, "episode": row.get("episode") or 0}
    # Resolver-backed streams use the service resume request only.
    # Avoid combining StartOffset with a second player seek during startup.
    _play(path, info, row.get("art"), 0 if path.startswith("plugin://") else start)


def _switch_stream():
    """Open Umbrella's native source-selection menu for the playing item."""
    show = xbmc.getInfoLabel("VideoPlayer.TVShowTitle").strip()
    title = xbmc.getInfoLabel("VideoPlayer.Title").strip()
    def number(value):
        try:
            return int(str(value or "").strip())
        except (TypeError, ValueError):
            return 0
    season = number(xbmc.getInfoLabel("VideoPlayer.Season"))
    episode = number(xbmc.getInfoLabel("VideoPlayer.Episode"))
    year = xbmc.getInfoLabel("VideoPlayer.Year").strip()
    row = None
    for value in STORE.list_widget_playback():
        if show and value.get("media_type") == "episode":
            if (str(value.get("show_title") or "").casefold() == show.casefold()
                    and number(value.get("season")) == season
                    and number(value.get("episode")) == episode):
                row = _decode_row(value)
                break
        elif not show and value.get("media_type") == "movie":
            if (str(value.get("title") or "").casefold() == title.casefold()
                    and (not year or str(value.get("year") or "") == year)):
                row = _decode_row(value)
                break
    if not row:
        _notify("This playing item is not yet in Kodi Home history")
        return
    from resources.lib.kodihome import preferred_umbrella_replay_path, safe_saved_replay_path
    stored = safe_saved_replay_path(row.get("file_path"))
    verified = safe_saved_replay_path((row.get("metadata") or {}).get("verified_umbrella_route"))
    path = preferred_umbrella_replay_path(row, verified, stored)
    if not path.startswith("plugin://plugin.video.umbrella/"):
        _notify("Umbrella source selection is unavailable for this item")
        return
    parsed = urlparse(path)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    query["action"] = "play_Item"
    source_path = urlunparse(parsed._replace(query=urlencode(query)))
    metadata = dict(row.get("metadata") or {})
    ids = (metadata.get("series_ids") if row.get("media_type") == "episode"
           else metadata.get("uniqueid")) or {}
    umbrella_meta = {
        "title": row.get("title") or title,
        "year": (metadata.get("series_year") if row.get("media_type") == "episode"
                 else row.get("year")) or "",
        "imdb": ids.get("imdb") or query.get("imdb") or "",
        "tmdb": ids.get("tmdb") or query.get("tmdb") or "",
        "tvdb": ids.get("tvdb") or query.get("tvdb") or "",
    }
    if row.get("media_type") == "episode":
        umbrella_meta.update({
            "season": row.get("season") or 0,
            "episode": row.get("episode") or 0,
            "tvshowtitle": row.get("show_title") or show,
            "premiered": metadata.get("premiered") or metadata.get("firstaired") or "",
        })
    # This is Umbrella's own Source Select context route. Calling play_Item
    # here can obey autoplay/continuous-play settings and bypass the list.
    path = "plugin://plugin.video.umbrella/?" + urlencode({
        "action": "alterSources",
        "url": source_path,
        "meta": json.dumps(umbrella_meta, separators=(",", ":")),
    })
    try:
        active = _rpc("Player.GetActivePlayers")[0]["playerid"]
        current = _rpc("Player.GetProperties", {
            "playerid": active, "properties": ["time"]
        }).get("time", {})
        seconds = int(current.get("hours", 0)) * 3600 + int(current.get("minutes", 0)) * 60 + int(current.get("seconds", 0))
    except Exception:
        seconds = int(float(row.get("position_seconds") or 0))
    xbmcgui.Window(10000).setProperty("KodiHome.ResumeRequest", json.dumps({
        "key": row["item_key"], "seconds": seconds, "expires": time.time() + 180,
        "checkpoint_on_stop": True,
        "identity": {k: row.get(k) for k in ("media_type", "title", "show_title", "season",
                                                "episode", "year", "kodi_db_id", "art", "metadata")},
    }))
    xbmc.executebuiltin("RunPlugin(%s)" % path)


def _hide_continue(params):
    STORE.hide_playback(params.get("key", ""))
    xbmcgui.Window(10000).setProperty("KodiHome.PlaybackRevision", str(time.time_ns()))
    xbmc.executebuiltin("Container.Refresh")


def _browse_series():
    """List locally tracked series without reading Umbrella's history database."""
    for raw in STORE.list_series_progress():
        row = _decode_row(raw)
        title = row.get("show_title") or "Unknown series"
        info = {"title": title, "tvshowtitle": title, "mediatype": "tvshow",
                "year": row.get("year") or 0,
                "plot": "Last watched: S%02dE%02d" % (int(row.get("season") or 0),
                                                       int(row.get("episode") or 0))}
        _video_item(title, _url(action="series_progress", show=title), info,
                    art=row.get("art"), folder=True)
    _finish("tvshows")


def _series_progress(show):
    rows = [row for row in STORE.list_local_progress()
            if str(row.get("show_title") or "").casefold() == str(show or "").casefold()]
    for row in rows:
        _continue_item(row)
    for row in STORE.list_next_episodes():
        if str(row.get("show_title") or "").casefold() == str(show or "").casefold():
            _continue_item(row, next_episode=True)
    _finish("episodes")


def _refresh_watchlist_metadata():
    """Refresh saved Watchlist rows from their current Kodi library entries."""
    home = xbmcgui.Window(10000)
    try:
        last = float(home.getProperty("KodiHome.WatchlistMetadataRefresh") or 0)
    except ValueError:
        last = 0
    if 0 <= time.time() - last < 3600:
        return
    home.setProperty("KodiHome.WatchlistMetadataRefresh", str(time.time()))
    for row in STORE.list_watchlist("all"):
        db_id = row.get("kodi_db_id")
        if int(db_id or 0) <= 0:
            # Recover explicit ISO premiere metadata embedded in the saved source.
            # Never execute a playback URL or infer a premiere from an episode date.
            try:
                metadata = row.get("metadata") or {}
                query = parse_qs(urlparse(metadata.get("source_path") or "").query)
                embedded = json.loads(query.get("meta", ["{}"])[0])
                if not isinstance(embedded, dict):
                    continue
                field = "release_date" if row["media_type"] == "movie" else "first_air_date"
                candidate = embedded.get(field) or query.get(field, [""])[0]
                if not isinstance(candidate, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", candidate):
                    ids = metadata.get("uniqueid")
                    tmdb_id = (ids.get("tmdb") if isinstance(ids, dict) else None) or embedded.get("tmdb_id") or embedded.get("tmdb") or query.get("tmdb_id", query.get("tmdb", [""]))[0]
                    if not str(tmdb_id or "").isdigit():
                        continue
                    if not xbmc.getCondVisibility("System.HasAddon(plugin.video.themoviedb.helper)"):
                        continue
                    target = "plugin://plugin.video.themoviedb.helper/?" + urlencode({
                        "info": "details", "tmdb_type": "movie" if row["media_type"] == "movie" else "tv",
                        "tmdb_id": tmdb_id,
                    })
                    result = _rpc("Files.GetDirectory", {"directory": target, "media": "video", "properties": ["premiered", "uniqueid"]})
                    entries = result.get("files") or []
                    matches = [entry for entry in entries if str((entry.get("uniqueid") or {}).get("tmdb", "")) == str(tmdb_id)]
                    if len(matches) != 1:
                        continue
                    candidate = matches[0].get("premiered")
                    if not isinstance(candidate, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", candidate):
                        continue
                from datetime import date
                candidate = date.fromisoformat(candidate).isoformat()
                STORE.refresh_watchlist_metadata({
                    "item_key": row["item_key"],
                    "title": row["title"],
                    "year": row.get("year"),
                    "release_date": candidate,
                    "metadata": metadata,
                })
            except Exception as exc:
                xbmc.log("Kodi Home external premiere lookup failed: %s" % exc, xbmc.LOGDEBUG)
            continue
        try:
            if row["media_type"] == "movie":
                details = _movie_details(db_id)
            elif row["media_type"] == "tvshow":
                details = _show_details(db_id)
            else:
                details = None
            if not details:
                continue
            metadata = row.get("metadata") or {}
            metadata["art"] = details.get("art") or metadata.get("art", {})
            metadata["uniqueid"] = details.get("uniqueid") or metadata.get("uniqueid", {})
            for key in ("plot", "genre", "rating", "mpaa", "runtime", "studio"):
                if details.get(key) not in (None, "", []):
                    metadata[key] = details[key]
            STORE.refresh_watchlist_metadata({
                "item_key": row["item_key"],
                "title": details.get("title") or row["title"],
                "year": details.get("year") or row.get("year"),
                "release_date": details.get("premiered") or row.get("release_date"),
                "metadata": metadata,
            })
        except Exception as exc:
            xbmc.log(
                "Kodi Home: watchlist metadata refresh failed for %s: %s" % (row.get("item_key"), exc),
                xbmc.LOGDEBUG,
            )


def _watchlist_items(bucket):
    for row in STORE.list_watchlist(bucket=bucket):
        metadata = dict(row.get("metadata") or {})
        dbid = int(row.get("kodi_db_id") or 0)
        # Saved metadata is enriched by the scheduled watchlist refresh.
        from resources.lib.kodihome.store import _release_date_value
        premiere = _release_date_value(row.get("release_date"))
        info = {
            "title": row["title"],
            "mediatype": row["media_type"],
            "year": row.get("year") or 0,
            "premiered": premiere.isoformat() if premiere else "",
            "plot": metadata.get("plot") or "",
            "genre": metadata.get("genre") or [],
            "rating": metadata.get("rating") or 0,
            "mpaa": metadata.get("mpaa") or "",
            "runtime": metadata.get("runtime") or 0,
            "studio": metadata.get("studio") or [],
        }
        properties = {"KodiHome.WatchlistWidget": bucket, "KodiHome.PremiereUK": premiere.strftime("%d %b %Y") if premiere else ""}
        remaining = STORE.get_series_episode_count(row["title"])
        if remaining is not None:
            properties["KodiHome.HistoryRemaining"] = str(remaining)
        ids = metadata.get("uniqueid") or {}
        for provider in ("tmdb", "imdb", "tvdb"):
            if ids.get(provider):
                properties[provider + "_id"] = str(ids[provider])
        if dbid > 0:
            info["dbid"] = dbid
        context = [("Remove from Watchlist", _url(action="remove_watchlist", key=row["item_key"]))]
        source_path = str(metadata.get("source_path") or "")
        if row["media_type"] == "tvshow" and int(row.get("kodi_db_id") or 0) > 0:
            target = _url(action="watchlist_show", key=row["item_key"])
            _video_item(row["title"], target, info, art=metadata.get("art"), properties=properties, context=context, folder=True)
        elif int(row.get("kodi_db_id") or 0) > 0:
            target = _url(action="play_library", media_type="movie", db_id=row["kodi_db_id"], start=0)
            _video_item(row["title"], target, info, art=metadata.get("art"), properties=properties, context=context)
        elif source_path.startswith("plugin://"):
            _video_item(
                row["title"],
                source_path,
                info,
                art=metadata.get("art"),
                properties=properties, context=context,
                folder=row["media_type"] == "tvshow",
            )
        else:
            _video_item(row["title"], "", info, art=metadata.get("art"), properties=properties, context=context)
    _finish()


def _watchlist_show(key):
    entries = [row for row in STORE.list_watchlist("all") if row["item_key"] == key]
    if not entries or int(entries[0].get("kodi_db_id") or 0) <= 0:
        _notify("This show is not linked to a Kodi library entry")
        _finish()
        return
    for episode in _library_episodes(entries[0]["kodi_db_id"]):
        label = "%s · S%02dE%02d · %s" % (
            episode.get("showtitle") or entries[0]["title"],
            episode.get("season") or 0,
            episode.get("episode") or 0,
            episode.get("title") or "",
        )
        info = {
            "title": episode.get("title", ""),
            "tvshowtitle": episode.get("showtitle", ""),
            "mediatype": "episode",
            "season": episode.get("season", 0),
            "episode": episode.get("episode", 0),
            "dbid": episode["episodeid"],
            "plot": episode.get("plot", ""),
        }
        _video_item(
            label,
            _url(action="play_library", media_type="episode", db_id=episode["episodeid"], start=0),
            info,
            art=episode.get("art"),
        )
    _finish()


def _add_library():
    _folder("Movies", _url(action="library_items", media_type="movie"))
    _folder("TV Shows", _url(action="library_items", media_type="tvshow"))
    _finish()


def _app_library_feed(package_name):
    """List library titles whose Kodi studio metadata matches this app."""
    if not ANDROID_PACKAGE_RE.fullmatch(package_name):
        _finish()
        return
    app = next((row for row in STORE.list_apps() if row["package_name"] == package_name), None)
    if not app:
        _finish()
        return
    if not _app_selected_studios(app) and not _app_match_terms(app):
        _finish()
        return

    for media_type, method, result_key, id_key, properties in (
        ("movie", "VideoLibrary.GetMovies", "movies", "movieid", ["title", "year", "premiered", "plot", "genre", "studio", "mpaa", "rating", "runtime", "art", "file", "uniqueid"]),
        ("tvshow", "VideoLibrary.GetTVShows", "tvshows", "tvshowid", ["title", "year", "premiered", "plot", "genre", "studio", "mpaa", "rating", "art", "uniqueid"]),
    ):
        result = _rpc(
            method,
            {
                "properties": properties,
                "limits": {"start": 0, "end": 1000},
                "sort": {"method": "title", "order": "ascending"},
            },
        )
        for entry in result.get(result_key, []):
            studios = entry.get("studio") or []
            if not isinstance(studios, (list, tuple)):
                studios = [studios]
            selected = {studio.casefold() for studio in _app_selected_studios(app)}
            normalized = [str(studio).strip().casefold() for studio in studios if str(studio).strip()]
            if selected:
                matched = any(studio in selected for studio in normalized)
            else:
                studio_text = " ".join(normalized)
                matched = any(term in studio_text for term in _app_match_terms(app))
            if not matched:
                continue
            db_id = entry.get(id_key)
            if not db_id:
                continue
            title = entry.get("title", "")
            info = {
                "title": title,
                "mediatype": media_type,
                "year": entry.get("year", 0),
                "premiered": entry.get("premiered", ""),
                "plot": entry.get("plot", ""),
                "genre": entry.get("genre", []),
                "studio": studios,
                "mpaa": entry.get("mpaa", ""),
                "rating": entry.get("rating", 0),
            }
            if media_type == "movie":
                info["duration"] = entry.get("runtime", 0)
            context = [("Add to Watchlist", _url(action="add_watchlist", media_type=media_type, db_id=db_id))]
            if media_type == "movie":
                target = _url(action="play_library", media_type="movie", db_id=db_id, start=0)
                _video_item(title, target, info, art=entry.get("art"), context=context)
            else:
                target = _url(action="app_library_show", db_id=db_id)
                _video_item(title, target, info, art=entry.get("art"), context=context, folder=True)
    _finish()


def _edit_app_studio_filter(params):
    package_name = params.get("package", "")
    app = next((row for row in STORE.list_apps() if row["package_name"] == package_name), None)
    if not app:
        _notify("App not found")
        return
    studios = {}
    for method, key in (("VideoLibrary.GetMovies", "movies"), ("VideoLibrary.GetTVShows", "tvshows")):
        result = _rpc(method, {"properties": ["studio"], "limits": {"start": 0, "end": 1000}})
        for entry in result.get(key, []):
            values = entry.get("studio") or []
            if not isinstance(values, (list, tuple)):
                values = [values]
            for studio in values:
                name = str(studio or "").strip()
                if name:
                    studios[name] = studios.get(name, 0) + 1
    choices = sorted(studios, key=str.casefold)
    if not choices:
        _notify("No studio names found in Kodi Library")
        return
    selected = {str(value).casefold() for value in _app_selected_studios(app)}
    labels = ["%s (%d titles)" % (name, studios[name]) for name in choices]
    preselected = [index for index, name in enumerate(choices) if name.casefold() in selected]
    result = xbmcgui.Dialog().multiselect(
        "Kodi Library studios for %s" % (app.get("title") or package_name),
        labels,
        preselect=preselected,
        useDetails=False,
    )
    if result is None:
        return
    STORE.update_app_studio_filter(package_name, [choices[index] for index in result])
    _notify("Spotlight studio filter saved" if result else "Studio filter cleared; using automatic matches")
    xbmc.executebuiltin("Container.Refresh")


def _app_library_show(show_id):
    show = _show_details(show_id)
    if not show:
        _finish()
        return
    for episode in _library_episodes(show_id):
        info = {
            "title": episode.get("title", ""),
            "tvshowtitle": episode.get("showtitle", show.get("title", "")),
            "mediatype": "episode",
            "season": episode.get("season", 0),
            "episode": episode.get("episode", 0),
            "plot": episode.get("plot", ""),
        }
        target = _url(action="play_library", media_type="episode", db_id=episode["episodeid"], start=0)
        _video_item(episode.get("title", ""), target, info, art=episode.get("art"))
    _finish()


def _library_items(media_type):
    if media_type == "movie":
        result = _rpc(
            "VideoLibrary.GetMovies",
            {
                "properties": ["title", "year", "premiered", "plot", "genre", "art", "file", "uniqueid"],
                "limits": {"start": 0, "end": 500},
                "sort": {"method": "title", "order": "ascending"},
            },
        )
        entries = result.get("movies", [])
        id_key = "movieid"
    else:
        result = _rpc(
            "VideoLibrary.GetTVShows",
            {
                "properties": ["title", "year", "premiered", "plot", "genre", "art", "uniqueid"],
                "limits": {"start": 0, "end": 500},
                "sort": {"method": "title", "order": "ascending"},
            },
        )
        entries = result.get("tvshows", [])
        id_key = "tvshowid"

    for entry in entries:
        db_id = entry.get(id_key)
        if not db_id:
            continue
        label = entry.get("title", "")
        target = _url(action="library_entry", media_type=media_type, db_id=db_id)
        add_target = _url(action="add_watchlist", media_type=media_type, db_id=db_id)
        info = {
            "title": label,
            "mediatype": "movie" if media_type == "movie" else "tvshow",
            "year": entry.get("year", 0),
            "plot": entry.get("plot", ""),
            "genre": entry.get("genre", []),
        }
        existing = STORE.find_watchlist_item({
            "item_key": "%s:%s" % (info["mediatype"], db_id),
            "media_type": info["mediatype"], "title": label,
            "year": info.get("year"), "kodi_db_id": db_id,
            "metadata": {"uniqueid": entry.get("uniqueid") or {}},
        })
        context = [("Remove from Watchlist", _url(action="remove_watchlist", key=existing["item_key"]))] if existing else [("Add to Watchlist", add_target)]
        _video_item(
            label,
            target,
            info,
            art=entry.get("art"),
            context=context,
            folder=True,
            properties={"KodiHome.LibraryItem": "true"},
        )
    _finish()


def _library_entry(media_type, db_id):
    details = _movie_details(db_id) if media_type == "movie" else _show_details(db_id)
    if not details:
        _notify("Kodi could not find this library item")
        _finish()
        return
    title = details.get("title", "")
    _folder("Add %s to Watchlist" % title, _url(action="add_watchlist", media_type=media_type, db_id=db_id), details.get("art"))
    _finish()


def _spotlight_watchlist():
    """Toggle the actual Spotlight movie or series, never the focused row."""
    prefix = "Container(301).ListItem."
    def label(field):
        return xbmc.getInfoLabel(prefix + field)
    media_type = label("DBType")
    if media_type not in ("movie", "tvshow"):
        _notify("Spotlight title is not a movie or series")
        return
    tmdb = label("UniqueID(tmdb)") or label("Property(tmdb_id)")
    db_id = label("DBID")
    db_id = int(db_id) if db_id.isdigit() else 0
    title = label("Title")
    if not title or not (tmdb.isdigit() or db_id > 0):
        _notify("Spotlight title has no reliable identifier")
        return
    year = label("Year")
    candidate = {
        "item_key": "%s:tmdb:%s" % (media_type, tmdb) if tmdb.isdigit() else "%s:%s" % (media_type, db_id),
        "media_type": media_type, "title": title,
        "year": int(year) if year.isdigit() else None,
        "kodi_db_id": db_id or None,
        "metadata": {"uniqueid": {provider: label("UniqueID(%s)" % provider) or label("Property(%s_id)" % provider)
                                   for provider in ("tmdb", "imdb", "tvdb")}},
    }
    existing = STORE.find_watchlist_item(candidate)
    matches = [existing] if existing else []
    if matches:
        for row in matches:
            STORE.remove_watchlist_item(row["item_key"])
        _notify("Removed from Watchlist")
    else:
        from resources.lib.kodihome.store import _release_date_value
        from datetime import datetime
        raw_premiere = label("Premiered")
        premiere = _release_date_value(raw_premiere)
        try:
            # Kodi's displayed label follows the configured regional format.
            premiere = datetime.strptime(raw_premiere, xbmc.getRegion("dateshort")).date()
        except (ValueError, TypeError):
            pass
        year = label("Year")
        STORE.add_watchlist_item({
            "item_key": "%s:tmdb:%s" % (media_type, tmdb) if tmdb.isdigit() else "%s:%s" % (media_type, db_id),
            "media_type": media_type,
            "kodi_db_id": db_id or None,
            "title": title,
            "year": int(year) if year.isdigit() else None,
            "release_date": premiere.isoformat() if premiere else None,
            "metadata": {"uniqueid": {"tmdb": tmdb} if tmdb.isdigit() else {},
                         "source_path": label("FolderPath"),
                         "plot": label("Plot"),
                         "art": {k: label("Art(%s)" % k) for k in ("poster", "fanart", "clearlogo")}},
        })
        _notify("Added to Watchlist")
    xbmcgui.Window(10000).setProperty("KodiHome.WatchlistRevision", str(time.time_ns()))


def _add_to_watchlist(media_type, db_id):
    if media_type == "movie":
        item = _movie_details(db_id)
        release_date = item.get("premiered") if item else None
        key = "movie:%s" % db_id
        item_type = "movie"
    else:
        item = _show_details(db_id)
        release_date = item.get("premiered") if item else None
        key = "tvshow:%s" % db_id
        item_type = "tvshow"

    if not item:
        _notify("Kodi could not find this library item")
        return
    STORE.add_watchlist_item(
        {
            "item_key": key,
            "media_type": item_type,
            "kodi_db_id": int(db_id),
            "title": item.get("title", ""),
            "year": item.get("year"),
            "release_date": release_date or None,
            "metadata": {
                "art": item.get("art", {}),
                "uniqueid": item.get("uniqueid", {}),
            },
        }
    )
    xbmcgui.Window(10000).setProperty("KodiHome.WatchlistRevision", str(__import__("time").time_ns()))
    _notify("Added to Watchlist")
    if HANDLE >= 0:
        _folder("Open Watchlist", _url(action="watchlist_items", bucket="all"))
        _finish()
    else:
        xbmc.executebuiltin("Container.Refresh")


def _remove(action, params):
    if action == "remove_watchlist":
        STORE.remove_watchlist_item(params.get("key", ""))
        xbmcgui.Window(10000).setProperty("KodiHome.WatchlistRevision", str(__import__("time").time_ns()))
    _notify("List updated")
    xbmc.executebuiltin("Container.Refresh")


def main():
    query = parse_qs(urlparse(sys.argv[2]).query if len(sys.argv) > 2 else "")
    params = {key: values[0] for key, values in query.items() if values}
    raw_query = sys.argv[2].lstrip("?") if len(sys.argv) > 2 else ""
    raw_prefix = "action=progress_widget_raw&path="
    if raw_query.startswith(raw_prefix):
        # The source URL is deliberately the final parameter; preserve its
        # percent escapes and nested query rather than parsing them as ours.
        source = raw_query[len(raw_prefix):]
        source = re.sub(r"(?:&(?:khprogress|khrefresh|revision)=[0-9]+)+$", "", source)
        nested = urlparse(source)
        if nested.netloc == ADDON_ID:
            nested_query = parse_qs(nested.query)
            params = {key: values[0] for key, values in nested_query.items() if values}
        else:
            params = {"action": "progress_widget", "path": source}
    action = params.get("action", "root")
    _perf("dispatch", action=action)

    # Compatibility for widgets created by the older local-list routes.
    if (action == "list" and params.get("name") in ("continue", "up_next")) or \
            action == "continue_watching":
        action = "on_deck"

    if action == "root":
        _root()
    elif action == "progress_sources":
        _progress_sources(params)
    elif action == "progress_widget":
        _progress_widget(params)
    elif action == "refresh_feed_cache":
        _refresh_feed_cache(params)
    elif action == "playback_diagnostics":
        _playback_diagnostics()
    elif action == "integration_diagnostics":
        _integration_diagnostics()
    elif action == "authorize_trakt":
        _authorize_trakt()
    elif action == "diagnostics":
        _diagnostics()
    elif action == "on_deck":
        _on_deck(params)
    elif action == "refresh_on_deck_cache":
        _refresh_on_deck_cache()
    elif action == "tmdb_helper_sources":
        _tmdb_helper_sources()
    elif action == "tmdb_widget":
        _tmdb_widget(params)
    elif action == "local_continue_watching":
        _continue_watching()
    elif action == "browse_series":
        _browse_series()
    elif action == "series_progress":
        _series_progress(params.get("show", ""))
    elif action == "play_local":
        _play_local(params)
    elif action == "switch_stream":
        _switch_stream()
    elif action == "hide_continue":
        _hide_continue(params)
    elif action == "apps":
        _app_groups()
    elif action == "kodi_favourites_browse":
        _kodi_favourites_browse()
    elif action == "kodi_favourites":
        _kodi_favourites()
    elif action == "refresh_kodi_favourites_widget":
        _refresh_kodi_favourites_widget(params)
    elif action == "run_kodi_favourite":
        _run_kodi_favourite(params)
    elif action == "umbrella_widget_configure":
        _umbrella_widget_configure()
    elif action == "umbrella_add_favourite":
        _add_umbrella_favourite(params)
    elif action == "umbrella_folder_widget":
        _umbrella_folder_widget()
    elif action == "umbrella_page_limit":
        _set_umbrella_page_limit()
    elif action == "umbrella_settings":
        _open_umbrella_settings()
    elif action == "umbrella_browse_add":
        _umbrella_browse_add_folder()
    elif action == "umbrella_add_network":
        _umbrella_add_network(params)
    elif action == "umbrella_folder_list":
        _umbrella_folder_list(params.get("state", "visible"))
    elif action == "umbrella_open_blocked":
        _umbrella_open_blocked(params)
    elif action == "umbrella_hide_folder":
        _umbrella_toggle_folder(params, show=False)
    elif action == "umbrella_show_folder":
        _umbrella_toggle_folder(params, show=True)
    elif action == "app_group":
        _app_group_route(params)
    elif action == "app_spotlight_seed":
        _app_spotlight_seed()
    elif action == "app_create_group":
        _create_app_group()
    elif action == "app_filter_group":
        _filter_app_group(params)
    elif action == "app_clear_group_filter":
        _clear_app_group_filter(params)
    elif action == "app_rename_group":
        _rename_app_group(int(params.get("group_id", 0)))
    elif action == "app_delete_group":
        _delete_app_group(int(params.get("group_id", 0)))
    elif action == "app_choose_group":
        _choose_app_group()
    elif action == "launcher_context":
        try:
            _launcher_context(params.get("target", ""))
        finally:
            if HANDLE >= 0:
                xbmcplugin.endOfDirectory(HANDLE, succeeded=True, cacheToDisc=False)
    elif action == "launcher_add_android":
        _launcher_add_android(int(params.get("group_id", 0)))
    elif action == "app_picker":
        _installed_app_picker(int(params.get("group_id", 0)))
    elif action == "app_add":
        _add_installed_app(params)
    elif action == "app_remove":
        _remove_app(params)
    elif action == "app_rename":
        _rename_app(params)
    elif action == "app_edit_art":
        _edit_app_art(params)
    elif action == "app_edit_studio_filter":
        _edit_app_studio_filter(params)
    elif action == "app_edit_background_folder":
        _edit_app_background_folder(params)
    elif action == "app_browse_feed":
        _browse_app_feed(params)
    elif action == "app_umbrella_feed_choose":
        _choose_app_umbrella_feed(params)
    elif action == "app_set_umbrella_feed":
        _set_app_umbrella_feed(params)
    elif action == "app_filtered_feed":
        _app_filtered_feed(params)
    elif action == "app_clear_hero":
        package_name = params.get("package", "")
        if ANDROID_PACKAGE_RE.fullmatch(package_name):
            STORE.update_app_feed(package_name, "")
            _notify("Hero source removed")
            xbmc.executebuiltin("Container.Refresh")
    elif action == "app_edit_feed":
        _edit_app_feed(params)
    elif action == "app_open_feed":
        _open_app_feed(params)
    elif action == "app_library_feed":
        _app_library_feed(params.get("package", ""))
    elif action == "app_library_show":
        _app_library_show(int(params.get("db_id", 0)))
    elif action == "refresh_app_spotlight":
        pass  # Compatibility with older installed skins; never steal focus.
    elif action == "app_youtube_feed":
        _use_youtube_public_feed(params)
    elif action == "app_iplayer_feed":
        _use_bbc_iplayer_popular_feed(params)
    elif action == "watchlist":
        _watchlist()
    elif action == "refresh_continue_metadata":
        _refresh_continue_metadata()
        if HANDLE >= 0:
            xbmcplugin.endOfDirectory(HANDLE, succeeded=True, cacheToDisc=False)
    elif action == "refresh_watchlist_metadata":
        before = STORE.list_watchlist("all")
        _refresh_watchlist_metadata()
        if before != STORE.list_watchlist("all"):
            xbmcgui.Window(10000).setProperty("KodiHome.WatchlistRevision", str(time.time_ns()))
        if HANDLE >= 0:
            xbmcplugin.endOfDirectory(HANDLE, succeeded=True, cacheToDisc=False)
    elif action == "watchlist_items":
        _watchlist_items(params.get("bucket", "all"))
    elif action == "watchlist_show":
        _watchlist_show(params.get("key", ""))
    elif action == "add_library":
        _add_library()
    elif action == "library_items":
        _library_items(params.get("media_type", "movie"))
    elif action == "library_entry":
        _library_entry(params.get("media_type", "movie"), int(params.get("db_id", 0)))
    elif action == "spotlight_watchlist":
        _spotlight_watchlist()
    elif action == "add_watchlist":
        _add_to_watchlist(params.get("media_type", "movie"), int(params.get("db_id", 0)))
    elif action.startswith("remove_"):
        _remove(action, params)
    elif action in ("hub_edit_hero", "hub_clear_hero"):
        _edit_hub_hero(params)
    elif action in ("hub_add", "hub_rename", "hub_remove", "hub_launch"):
        _hub_action(params)
        _finish()
    elif action == "refresh_widget":
        home = xbmcgui.Window(10000)
        control = home.getProperty("KodiHome.FocusedWidget")
        if control.isdigit():
            path = xbmc.getInfoLabel("Container(%s).FolderPath" % control)
            key = "KodiHome.ManualWidgetRefresh." + control
            if path.startswith("plugin://plugin.video.kodihome/?"):
                home.setProperty(key, str(time.time_ns()))
            else:
                home.clearProperty(key)
                xbmc.log("Kodi Home: skipped URL revision for non-Kodi Home widget", xbmc.LOGDEBUG)
    elif action == "refresh_launcher":
        group_id = params.get("group_id", "")
        control = params.get("control", "")
        if group_id.isdigit() and control.isdigit():
            home = xbmcgui.Window(10000)
            flag = "KodiHome.LauncherDirty." + group_id
            if (home.getProperty(flag) == "true"
                    and not home.getProperty("KodiHome.LauncherReturn")
                    and xbmc.getCondVisibility("Control.HasFocus(%s)" % control)
                    and xbmc.getInfoLabel("Container(%s).ListItem.Property(KodiHome.LauncherGroup)" % control) == group_id):
                home.clearProperty(flag)
                home.setProperty("KodiHome.LauncherRevision.%s" % control, str(time.time()))
    elif action == "launch_app":
        package_name = params.get("package", "")
        if ANDROID_PACKAGE_RE.fullmatch(package_name):
            group_id = int(params.get("group_id", 0))
            if group_id and STORE.get_app_group(group_id):
                STORE.launcher_state(group_id, "app:" + package_name, opened=True)
                xbmc.log("Kodi Home MRU: saved app=%s group=%s" % (package_name, group_id), xbmc.LOGWARNING)
                xbmcgui.Window(10000).setProperty("KodiHome.LauncherDirty.%s" % group_id, "true")
            _queue_launcher_return(group_id, "android")
            _finish()
            xbmc.executebuiltin("StartAndroidActivity(%s)" % package_name)
            return
        else:
            _notify("Invalid Android package name")
        _finish()
    elif action == "play_library":
        _play_library(params.get("media_type", "episode"), int(params.get("db_id", 0)), int(params.get("start", 0)))
    else:
        if HANDLE >= 0:
            xbmcplugin.setResolvedUrl(HANDLE, False, xbmcgui.ListItem())
    _perf("request", PLUGIN_STARTED, action=action)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        xbmc.log("Kodi Home UI failed: %s" % exc, xbmc.LOGERROR)
        if HANDLE >= 0:
            try:
                xbmcplugin.setResolvedUrl(HANDLE, False, xbmcgui.ListItem())
            except Exception:
                xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
