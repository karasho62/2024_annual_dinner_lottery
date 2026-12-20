$ErrorActionPreference = 'Stop'
$v = $PSScriptRoot
$lines = @('大家好，我是饭团。','欢迎，幸运嘉宾！','谢谢大家。')
$voice = New-Object -ComObject SAPI.SpVoice
$voice.Voice = ($voice.GetVoices() | Where-Object { $_.GetDescription() -like '*Huihui*' } |Select-Object -First 1)
$voice.Rate = 4
for ($i=0;$i -lt $lines.Count;$i++){
    $stream = New-Object -ComObject SAPI.SpFileStream
    $stream.Open("$v/phrase$i.wav",3,$false)
    try {
        $voice.AudioOutputStream=$stream
        if ($null -eq $voice.AudioOutputStream){throw 'no audio sink'}
        [void]$voice.Speak($lines[$i],0)
    } finally { $stream.Close() }
    ffprobe -v error -show_entries format=duration -of default=noprint_wrappers=1 "$v/phrase$i.wav"
}
ffmpeg -v error -y -i "$v/phrase0.wav" -i "$v/phrase1.wav" -i "$v/phrase2.wav" -filter_complex "[0:a]adelay=120:all=1[a];[1:a]adelay=2110:all=1[b];[2:a]adelay=8080:all=1[c];[a][b][c]amix=inputs=3:normalize=0,apad,atrim=duration=10" -ar 44100 "$v/take.wav"
