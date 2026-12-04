# XAML（winUI)

```xaml
<Grid>
	<Grid.RowDefiniitons>
    	<RowDefinition Height="Auto"/> //按填充内容而定
        <RowDefinition Height="*"/>  占据剩余空间
        <Roedefinition Height="60"/>
    </Grid.RowDefiniitons>
    
    <TextBlock Text="五子棋" FontSize="24"/>
    <Grid Grid.Row="1"></Grid>
    <TextBlock Grid.Row="2" Text="就绪"/>
</Grid>


<Grid>
    <Grid.ColumnDefinitions>
        <ColumnDefinition Width="Auto"/>
        <ColumnDefinition Width="*"/>
    </Grid.ColumnDefinitions>
    <Grid.RowDefinitions>
        <RowDefinition Height="Auto"/>
        <RowDefinition Height="Auto"/>
    </Grid.RowDefinitions>

    <TextBlock Text="用户名：" Margin="4"/>
    <TextBox Grid.Column="1" Margin="4"/>

    <TextBlock Grid.Row="1" Text="密码：" Margin="4"/>
    <PasswordBox Grid.Row="1" Grid.Column="1" Margin="4"/>
</Grid>



```

